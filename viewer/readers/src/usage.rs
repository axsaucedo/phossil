//! read_usage(): one row for each answer of a model, with its tokens.
use crate::calls::{self, SessionFile};
use crate::asked::{Asked, FromFiles};
use crate::detect::Provider;
use serde_json::Value;
use std::collections::HashMap;
use std::path::Path;

/// Input without the cache, output, written to the cache, read from it.
pub type Tokens = [i64; 4];

#[derive(Default)]
pub struct UsageRow {
    pub source: &'static str,
    pub session_id: String,
    pub project_path: Option<String>,
    pub file_path: String,
    pub is_agent: bool,
    pub timestamp: Option<String>,
    pub model: Option<String>,
    pub message_id: Option<String>,
    pub tokens: Tokens,
    /// How many of the tokens written to the cache are kept for an hour and not for five minutes. They cost more.
    pub long: i64,
}

pub struct Usage;

impl FromFiles for Usage {
    type File = SessionFile;
    type Row = UsageRow;

    fn files(base: &Path, source: Option<&str>) -> Vec<SessionFile> {
        calls::session_files(base, source)
    }

    fn path(file: &SessionFile) -> &Path {
        &file.path
    }

    fn read(file: &SessionFile, asked: &Asked) -> Vec<UsageRow> {
        let mut usage = UsageOf::new(file);
        asked.each_record(&file.path, &mut |record, _| usage.take(&record));
        usage.rows()
    }
}

pub struct UsageOf<'a> {
    file: &'a SessionFile,
    rows: Vec<UsageRow>,
    /// The row of each answer, by its id.
    known: HashMap<String, usize>,
    folder: Option<String>,
    session: Option<String>,
    model: Option<String>,
    /// The session whose records Codex writes: this one, or the one it was forked from.
    root: Option<String>,
    before: Option<Tokens>,
    closing: Vec<UsageRow>,
}

fn text(value: &Value, name: &str) -> Option<String> {
    value.get(name).and_then(Value::as_str).map(str::to_string)
}

fn numbers(usage: &Value, names: [&str; 4]) -> Tokens {
    names.map(|name| usage.get(name).and_then(Value::as_i64).unwrap_or(0))
}

/// Codex and Copilot count the cache as a part of the input.
fn without_cache([input, output, write, read]: Tokens) -> Tokens {
    [(input - write - read).max(0), output, write, read]
}

impl<'a> UsageOf<'a> {
    pub fn new(file: &'a SessionFile) -> Self {
        UsageOf { file, rows: Vec::new(), known: HashMap::new(), folder: None, session: None, model: None, root: None, before: None, closing: Vec::new() }
    }

    pub fn take(&mut self, record: &Value) {
        match self.file.provider {
            Provider::Codex => self.codex(record),
            Provider::Copilot => self.copilot(record),
            _ => self.claude(record),
        }
    }

    /// Copilot tells the sum again when it closes. That counts only where no answer told its own use.
    pub fn rows(self) -> Vec<UsageRow> {
        if self.rows.is_empty() { self.closing } else { self.rows }
    }

    fn row(&self, at: Option<String>, model: Option<String>, message_id: Option<String>, tokens: Tokens) -> UsageRow {
        UsageRow {
            source: self.file.provider.name(),
            session_id: self.session.clone().unwrap_or_else(|| self.file.session_id.clone()),
            project_path: self.folder.clone(),
            file_path: self.file.path.to_string_lossy().into_owned(),
            is_agent: self.file.is_agent,
            timestamp: at,
            model,
            message_id,
            tokens,
            long: 0,
        }
    }

    fn claude(&mut self, record: &Value) {
        self.folder = text(record, "cwd").or(self.folder.take());
        self.session = self.session.take().or_else(|| text(record, "sessionId"));
        if text(record, "type").as_deref() != Some("assistant") {
            return;
        }
        let Some((message, usage)) = record.get("message").and_then(|m| Some((m, m.get("usage")?))) else { return };
        let tokens = numbers(usage, ["input_tokens", "output_tokens", "cache_creation_input_tokens", "cache_read_input_tokens"]);
        let long = usage.pointer("/cache_creation/ephemeral_1h_input_tokens").and_then(Value::as_i64).unwrap_or(0).clamp(0, tokens[2]);
        let id = text(message, "id").or_else(|| text(record, "uuid"));
        // Each part of an answer is a record with the use of all of it, and the use grows while the answer does.
        if let Some(&known) = id.as_ref().and_then(|id| self.known.get(id)) {
            if tokens.iter().sum::<i64>() > self.rows[known].tokens.iter().sum() {
                (self.rows[known].tokens, self.rows[known].long) = (tokens, long);
            }
            return;
        }
        if let Some(id) = &id {
            self.known.insert(id.clone(), self.rows.len());
        }
        self.rows.push(UsageRow { long, ..self.row(text(record, "timestamp"), text(message, "model"), id, tokens) });
    }

    fn codex(&mut self, record: &Value) {
        let Some(data) = record.get("payload") else { return };
        self.folder = text(data, "cwd").or(self.folder.take());
        self.model = text(data, "model").or(self.model.take());
        if text(record, "type").as_deref() == Some("session_meta") {
            self.session = self.session.take().or_else(|| text(data, "id"));
            self.root = text(data, "id").or(self.root.take());
        }
        let Some(info) = data.get("info").filter(|_| text(data, "type").as_deref() == Some("token_count")) else { return };
        let names = ["input_tokens", "output_tokens", "cache_write_input_tokens", "cached_input_tokens"];
        let Some(total) = info.get("total_token_usage").map(|usage| numbers(usage, names)) else { return };
        // The same total told again is no new answer.
        if self.before == Some(total) {
            return;
        }
        let before = self.before.replace(total).unwrap_or_default();
        let last = info.get("last_token_usage").map(|usage| numbers(usage, names));
        let tokens = last.unwrap_or_else(|| std::array::from_fn(|i| (total[i] - before[i]).max(0)));
        // Codex gives an answer no id. A fork tells the answers before it again at new times, but with the same totals.
        let id = self.root.as_ref().map(|root| format!("{root}/{}-{}-{}-{}", total[0], total[1], total[2], total[3]));
        self.rows.push(self.row(text(record, "timestamp"), self.model.clone(), id, without_cache(tokens)));
    }

    fn copilot(&mut self, record: &Value) {
        let Some(data) = record.get("data") else { return };
        self.folder = text(data.get("context").unwrap_or(data), "cwd").or(self.folder.take());
        let names = ["inputTokens", "outputTokens", "cacheWriteTokens", "cacheReadTokens"];
        match (text(record, "type").as_deref(), data.get("usage"), data.get("modelMetrics").and_then(Value::as_object)) {
            (Some("session.usage_record"), Some(usage), _) => {
                self.rows.push(self.row(text(record, "timestamp"), text(usage, "model"), text(record, "id"), without_cache(numbers(usage, names))));
            }
            (Some("session.shutdown"), _, Some(models)) => {
                // The last closing has the sums of the whole session.
                self.closing = models.iter().filter_map(|(model, about)| Some(self.row(text(record, "timestamp"), Some(model.clone()), None, without_cache(numbers(about.get("usage")?, names))))).collect();
            }
            _ => {}
        }
    }
}
