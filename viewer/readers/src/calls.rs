//! read_calls(): one row for each tool call, with what came back and how it ended.
//!
//! read_conversations() has the words of a session and leaves out what tools printed. Here a call is joined with
//! its result, so failures and waiting can be counted. Output is large, so files are read one by one, see stream.rs.
use crate::detect::{self, Provider};
use crate::asked::{Asked, FromFiles};
use crate::utils;
use serde_json::Value;
use std::collections::HashMap;
use std::path::{Path, PathBuf};

#[derive(Default)]
pub struct CallRow {
    pub source: &'static str,
    pub session_id: String,
    pub project_path: Option<String>,
    pub file_path: String,
    pub is_agent: bool,
    pub tool_name: Option<String>,
    pub tool_use_id: Option<String>,
    pub tool_input: Option<String>,
    pub started_at: Option<String>,
    pub ended_at: Option<String>,
    pub outcome: &'static str,
    pub refused_by: Option<&'static str>,
    pub output: Option<String>,
    pub line_number: i64,
    pub result_line: Option<i64>,
}

pub struct Calls;

/// The file of a session, or of a subagent.
pub struct SessionFile {
    pub provider: Provider,
    pub session_id: String,
    pub is_agent: bool,
    pub path: PathBuf,
}

/// The files of a provider that writes a file of JSON lines for each session.
pub fn session_files(base: &Path, source: Option<&str>) -> Vec<SessionFile> {
    let provider = detect::resolve_provider(base, source);
    let of = |session_id, is_agent, path| SessionFile { provider, session_id, is_agent, path };
    match provider {
        Provider::Claude => utils::discover_conversation_files(base).into_iter().map(|(_, agent, path)| of(utils::fallback_session_id(&path), agent, path)).collect(),
        Provider::ClaudeDesktop => utils::discover_claude_desktop_files(base).into_iter().map(|(_, agent, path)| of(utils::fallback_session_id(&path), agent, path)).collect(),
        Provider::Codex => utils::discover_codex_rollout_files(base).into_iter().map(|(id, path)| of(id, false, path)).collect(),
        Provider::Copilot => utils::discover_copilot_event_files(base).into_iter().map(|(id, path)| of(id, false, path)).collect(),
        _ => Vec::new(),
    }
}

impl FromFiles for Calls {
    type File = SessionFile;
    type Row = CallRow;

    fn files(base: &Path, source: Option<&str>) -> Vec<SessionFile> {
        session_files(base, source)
    }

    fn path(file: &SessionFile) -> &Path {
        &file.path
    }

    fn read(file: &SessionFile, asked: &Asked) -> Vec<CallRow> {
        let mut calls = CallsOf::new(file);
        asked.each_record(&file.path, &mut |record, line| calls.take(&record, line));
        calls.rows
    }
}

/// The calls of one file while it is read.
pub struct CallsOf<'a> {
    file: &'a SessionFile,
    pub rows: Vec<CallRow>,
    /// The row of each call, by its id.
    open: HashMap<String, usize>,
    folder: Option<String>,
    session: Option<String>,
    ended: Option<i64>,
    /// A refusal of Copilot that named no call.
    loose: Option<usize>,
}

fn text<'a>(value: &'a Value, name: &str) -> Option<&'a str> {
    value.get(name).and_then(Value::as_str)
}

impl<'a> CallsOf<'a> {
    pub fn new(file: &'a SessionFile) -> Self {
        CallsOf { file, rows: Vec::new(), open: HashMap::new(), folder: None, session: None, ended: None, loose: None }
    }

    pub fn take(&mut self, record: &Value, line: i64) {
        match self.file.provider {
            Provider::Codex => self.codex(record, line),
            Provider::Copilot => self.copilot(record, line),
            _ => self.claude(record, line),
        }
    }

    /// The line of the result that was read last.
    pub fn last_result(&self) -> Option<i64> {
        self.ended
    }

    /// What one record says a call printed, for who knows where that record stands and does not want to read the file.
    pub fn output_in(file: &SessionFile, id: &str, record: &Value) -> Option<String> {
        let mut calls = CallsOf::new(file);
        calls.begin(Some(id), None, None, None, 0);
        calls.take(record, 1);
        calls.rows.into_iter().find(|row| row.tool_use_id.as_deref() == Some(id))?.output
    }

    fn begin(&mut self, id: Option<&str>, tool: Option<&str>, input: Option<String>, at: Option<&str>, line: i64) -> usize {
        self.rows.push(CallRow {
            source: self.file.provider.name(),
            session_id: self.session.clone().unwrap_or_else(|| self.file.session_id.clone()),
            project_path: self.folder.clone(),
            file_path: self.file.path.to_string_lossy().into_owned(),
            is_agent: self.file.is_agent,
            tool_name: tool.map(str::to_string),
            tool_use_id: id.map(str::to_string),
            tool_input: input,
            started_at: at.map(str::to_string),
            outcome: "unfinished",
            line_number: line,
            ..Default::default()
        });
        let row = self.rows.len() - 1;
        if let Some(id) = id {
            self.open.insert(id.to_string(), row);
        }
        row
    }

    fn end(&mut self, id: &str, at: Option<&str>, (outcome, by): (&'static str, Option<&'static str>), output: String, line: i64) {
        // The first result that says how it went counts. Codex tells the end of a command twice.
        if let Some(row) = self.open.get(id).map(|&i| &mut self.rows[i]).filter(|row| row.result_line.is_none() || row.outcome == "unknown" && outcome != "unknown") {
            (row.outcome, row.refused_by, row.result_line, self.ended) = (outcome, by, Some(line), Some(line));
            row.ended_at = at.map(str::to_string);
            row.output = Some(output);
        }
    }

    fn claude(&mut self, record: &Value, line: i64) {
        let at = text(record, "timestamp");
        if let Some(folder) = text(record, "cwd") {
            self.folder = Some(folder.to_string());
        }
        if self.session.is_none() {
            self.session = text(record, "sessionId").map(str::to_string);
        }
        // Other records can hold copies of a message, such as what was sent to the model.
        if !matches!(text(record, "type"), Some("user" | "assistant")) {
            return;
        }
        for block in record.pointer("/message/content").and_then(Value::as_array).into_iter().flatten() {
            match text(block, "type") {
                Some("tool_use") => {
                    self.begin(text(block, "id"), text(block, "name"), block.get("input").map(Value::to_string), at, line);
                }
                Some("tool_result") => {
                    let output = block.get("content").map(utils::extract_text_content).unwrap_or_default();
                    let ended = claude_outcome(block, &output, text(record, "toolDenialKind"));
                    self.end(text(block, "tool_use_id").unwrap_or_default(), at, ended, output, line);
                }
                _ => {}
            }
        }
    }

    fn codex(&mut self, record: &Value, line: i64) {
        let (at, Some(data)) = (text(record, "timestamp"), record.get("payload")) else { return };
        if let Some(folder) = text(data, "cwd") {
            self.folder = Some(folder.to_string());
        }
        match text(data, "type") {
            _ if text(record, "type") == Some("session_meta") && self.session.is_none() => self.session = text(data, "id").map(str::to_string),
            Some("function_call" | "custom_tool_call") => {
                let input = data.get("arguments").or_else(|| data.get("input")).map(|v| v.as_str().map_or_else(|| v.to_string(), str::to_string));
                self.begin(text(data, "call_id"), text(data, "name"), input, at, line);
            }
            Some("function_call_output" | "custom_tool_call_output") => {
                let output = data.get("output").map(utils::extract_text_content).unwrap_or_default();
                let ended = match exit_code(&output) { Some(0) => "ok", Some(_) => "failed", None => "unknown" };
                self.end(text(data, "call_id").unwrap_or_default(), at, (ended, None), output, line);
            }
            Some("item_completed") => {
                let Some(item) = data.get("item").filter(|item| text(item, "type") == Some("CommandExecution")) else { return };
                let time = |name| data.get(name).and_then(Value::as_i64).map(|ms| utils::epoch_ms_to_iso(ms).replace('Z', &format!(".{:03}Z", ms.rem_euclid(1000))));
                let (id, start, end) = (text(item, "id").unwrap_or_default(), time("started_at_ms"), time("completed_at_ms"));
                // A script can run commands that no other record names.
                if !self.open.contains_key(id) {
                    let command = item.get("command").map(|c| serde_json::json!({ "command": c }).to_string());
                    self.begin(Some(id), Some("command"), command, start.as_deref().or(at), line);
                }
                let output = text(item, "aggregated_output").unwrap_or_default().to_string();
                let ended = match text(item, "status") {
                    Some("completed") => ("ok", None),
                    Some("failed") => ("failed", None),
                    Some("declined") if output.contains("rejected by user") => ("refused", Some("owner")),
                    Some("declined") => ("refused", Some("rule")),
                    _ => ("unknown", None),
                };
                self.end(id, end.as_deref().or(at), ended, output, line);
            }
            _ => {}
        }
    }

    fn copilot(&mut self, record: &Value, line: i64) {
        let (at, Some(data)) = (text(record, "timestamp"), record.get("data")) else { return };
        if let Some(folder) = data.get("context").unwrap_or(data).get("cwd").and_then(Value::as_str) {
            self.folder = Some(folder.to_string());
        }
        let id = text(data, "toolCallId");
        match text(record, "type") {
            Some("tool.execution_start") => {
                self.begin(id, text(data, "toolName"), data.get("arguments").map(Value::to_string), at, line);
            }
            Some("tool.execution_complete") => {
                // A command that ends with an error still counts as a success of the tool, so its exit code is asked too.
                let exit = data.pointer("/shellExecution/exitCode").and_then(Value::as_i64).unwrap_or(0);
                let failed = data.get("success") == Some(&Value::Bool(false)) || exit != 0;
                let output = data.pointer("/result/content").or_else(|| data.pointer("/error/message")).map(utils::extract_text_content).unwrap_or_default();
                // What was refused also ends, as a failure with this code. An older refusal that named no call is this one.
                let refused = matches!(data.pointer("/error/code").and_then(Value::as_str), Some("denied" | "rejected"));
                let mut by = None;
                if let Some(loose) = self.loose.take().filter(|_| refused) {
                    by = self.rows.remove(loose).refused_by;
                    self.open.values_mut().filter(|row| **row > loose).for_each(|row| *row -= 1);
                }
                let ended = if refused { ("refused", by.or(Some("rule"))) } else { (if failed { "failed" } else { "ok" }, None) };
                self.end(id.unwrap_or_default(), at, ended, output, line);
            }
            Some("permission.completed") => {
                let kind = data.pointer("/result/kind").and_then(Value::as_str).unwrap_or_default();
                if kind.starts_with("denied") {
                    let by = Some(if kind == "denied-interactively-by-user" { "owner" } else { "rule" });
                    if id.is_some_and(|id| self.open.contains_key(id)) {
                        return self.end(id.unwrap_or_default(), at, ("refused", by), String::new(), line);
                    }
                    // It names no call, so it is a row of its own.
                    let row = self.begin(id, None, None, at, line);
                    (self.rows[row].outcome, self.rows[row].refused_by, self.loose) = ("refused", by, Some(row));
                }
            }
            _ => {}
        }
    }
}

/// How a command of Codex ended, if the head of its output says so. What it printed itself comes after the head.
fn exit_code(output: &str) -> Option<i64> {
    if output.starts_with('{') {
        return serde_json::from_str::<Value>(output).ok()?.pointer("/metadata/exit_code")?.as_i64();
    }
    let head = output.split("\nOutput:").next().unwrap_or_default().lines().take(6);
    head.filter_map(|line| line.strip_prefix("Process exited with code ").or_else(|| line.strip_prefix("Exit code: "))).find_map(|code| code.trim().parse().ok())
}

/// How a call of Claude Code ended, and who refused it.
fn claude_outcome(result: &Value, output: &str, denial: Option<&str>) -> (&'static str, Option<&'static str>) {
    match denial {
        Some("interrupted" | "cancelled") => return ("stopped", None),
        Some("user-rejected") => return ("refused", Some("owner")),
        Some("automode-blocked") => return ("refused", Some("classifier")),
        Some(_) => return ("refused", Some("rule")),
        None => {}
    }
    if result.get("is_error") != Some(&Value::Bool(true)) {
        ("ok", None)
    } else if output.trim_start().starts_with("The user doesn't want to") {
        // Files from before toolDenialKind have only this sentence.
        ("refused", Some("owner"))
    } else {
        ("failed", None)
    }
}
