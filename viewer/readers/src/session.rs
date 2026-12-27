//! A whole session in one pass over its file: what was said and by whom, the calls with their results, the tokens, and
//! where each result stands in the file.
use crate::calls::{CallRow, CallsOf, SessionFile};
use crate::detect::Provider;
use crate::usage::{UsageOf, UsageRow};
use crate::utils;
use serde_json::Value;
use std::collections::HashMap;
use std::io::{BufRead, BufReader};

#[derive(Clone, Copy, PartialEq, Eq, Debug)]
pub enum Who {
    /// Typed by the person.
    Person,
    Agent,
    /// What the agent thought before it answered.
    Thought,
    /// Sent in the person's place by a program, such as a hook, a notice, or the agent that started this one.
    Program,
}

pub struct Said {
    pub line: i64,
    pub at: Option<String>,
    pub who: Who,
    pub text: String,
}

#[derive(Default)]
pub struct Session {
    pub id: String,
    /// The session that started this one.
    pub parent: Option<String>,
    /// Whether a person sat at it. Runs of `claude -p` and `codex exec` have none.
    pub attended: bool,
    pub folder: Option<String>,
    pub branch: Option<String>,
    pub title: Option<String>,
    pub said: Vec<Said>,
    pub calls: Vec<CallRow>,
    pub usage: Vec<UsageRow>,
    /// Where the record of a line begins, and its length, for the lines on which a call or a result stands.
    pub places: HashMap<i64, (u64, u64)>,
    pub lines: i64,
}

/// Codex tells what was said up to three times, and which ones are there depends on its version.
#[derive(Default)]
struct Told {
    items: Vec<Said>,
    events: Vec<Said>,
    answers: Vec<Said>,
}

impl Told {
    fn best(self) -> Vec<Said> {
        [self.items, self.events, self.answers].into_iter().find(|said| !said.is_empty()).unwrap_or_default()
    }
}

fn text<'a>(value: &'a Value, name: &str) -> Option<&'a str> {
    value.get(name).and_then(Value::as_str)
}

pub fn read(file: &SessionFile) -> Option<Session> {
    let (mut calls, mut usage) = (CallsOf::new(file), UsageOf::new(file));
    let mut session = Session { id: file.session_id.clone(), attended: !file.is_agent, ..Default::default() };
    let (mut person, mut agent, mut named, mut has_id) = (Told::default(), Told::default(), false, false);
    let mut reader = BufReader::with_capacity(1 << 20, std::fs::File::open(&file.path).ok()?);
    let (mut raw, mut start) = (Vec::new(), 0u64);
    loop {
        raw.clear();
        // The last line of a session that is being written can be half there. It is read when it is whole.
        if reader.read_until(b'\n', &mut raw).ok()? == 0 || raw.last() != Some(&b'\n') {
            break;
        }
        session.lines += 1;
        let (line, place) = (session.lines, (start, raw.len() as u64));
        start += raw.len() as u64;
        let Some(record) = utils::record(&raw) else { continue };
        let ended = calls.rows.len();
        calls.take(&record, line);
        usage.take(&record);
        if calls.rows.len() > ended || calls.last_result() == Some(line) {
            session.places.insert(line, place);
        }
        match file.provider {
            Provider::Codex => codex(&record, line, &mut session, &mut person, &mut agent, &mut has_id),
            Provider::Copilot => copilot(&record, line, &mut session),
            _ => claude(&record, line, &mut session, file.is_agent, &mut named),
        }
    }
    session.said.extend(person.best());
    session.said.extend(agent.best());
    session.said.sort_by_key(|said| said.line);
    if file.is_agent {
        // The file of a subagent carries the id of the session that started it.
        let own = file.path.file_stem()?.to_string_lossy().into_owned();
        session.parent = Some(std::mem::replace(&mut session.id, own));
        let about = std::fs::read(file.path.with_extension("meta.json")).ok().and_then(|raw| serde_json::from_slice::<Value>(&raw).ok());
        session.title = about.as_ref().and_then(|about| text(about, "description")).map(str::to_string);
    }
    if file.provider == Provider::Copilot {
        let about = file.path.parent().and_then(utils::read_workspace_yaml);
        session.title = about.and_then(|about| about.name.or(about.summary)).filter(|name| !name.is_empty());
    }
    session.calls = calls.rows;
    session.usage = usage.rows();
    Some(session)
}

fn claude(record: &Value, line: i64, session: &mut Session, is_agent: bool, named: &mut bool) {
    let kind = text(record, "type").unwrap_or_default();
    match kind {
        // The name that the person gave counts more than the one that Claude Code made up.
        "custom-title" => (session.title, *named) = (text(record, "customTitle").map(str::to_string), true),
        "ai-title" if !*named => session.title = text(record, "aiTitle").map(str::to_string),
        _ => {}
    }
    if !matches!(kind, "user" | "assistant" | "attachment") {
        return;
    }
    if let (Some(id), true) = (text(record, "sessionId"), session.said.is_empty() && session.folder.is_none()) {
        session.id = id.to_string();
    }
    if let Some(folder) = text(record, "cwd") {
        session.folder.get_or_insert_with(|| folder.to_string());
    }
    if let Some(branch) = text(record, "gitBranch") {
        session.branch = Some(branch.to_string());
    }
    if text(record, "entrypoint").is_some_and(|by| by != "cli") {
        session.attended = false;
    }
    let mut say = |who, words: String| {
        if !words.trim().is_empty() {
            session.said.push(Said { line, at: text(record, "timestamp").map(str::to_string), who, text: words });
        }
    };
    let by_person = |from: &Value| from.pointer("/origin/kind").is_none_or(|kind| kind == "human");
    let flag = |name| record.get(name) == Some(&Value::Bool(true));
    let content = record.pointer("/message/content");
    match kind {
        "attachment" => {
            let queued = record.get("attachment").filter(|about| text(about, "type") == Some("queued_command"));
            if let Some(queued) = queued {
                let who = if by_person(queued) && !is_agent { Who::Person } else { Who::Program };
                say(who, queued.get("prompt").map(utils::extract_text_content).unwrap_or_default());
            }
        }
        "assistant" => {
            for block in content.and_then(Value::as_array).into_iter().flatten() {
                match text(block, "type") {
                    Some("text") => say(Who::Agent, text(block, "text").unwrap_or_default().to_string()),
                    Some("thinking") => say(Who::Thought, text(block, "thinking").unwrap_or_default().to_string()),
                    _ => {}
                }
            }
        }
        _ => {
            let results = content.and_then(Value::as_array).is_some_and(|blocks| blocks.iter().any(|block| text(block, "type") == Some("tool_result")));
            let mut words = content.map(utils::extract_text_content).unwrap_or_default();
            if results {
                // What a tool printed is with its call. Words beside it are a message.
                let texts = content.and_then(Value::as_array).into_iter().flatten().filter(|block| text(block, "type") == Some("text")).filter_map(|block| text(block, "text"));
                words = texts.collect::<Vec<_>>().join("\n");
            } else if words.trim().is_empty() && content.and_then(Value::as_array).is_some_and(|blocks| blocks.iter().any(|block| text(block, "type") == Some("image"))) {
                words = "[a picture]".into();
            }
            if let Some(command) = command(&words) {
                return say(Who::Person, command);
            }
            // What a program writes there begins with a tag of its own, such as <task-notification>. HTML has no such tags.
            let tag = words.trim_start().strip_prefix('<').and_then(|rest| rest.split(['>', ' ', '\n']).next()).unwrap_or_default();
            let tagged = tag.contains(['-', '_']) && tag.bytes().all(|b| b.is_ascii_lowercase() || b"-_".contains(&b)) || words.starts_with("[Request interrupted by user");
            let person = by_person(record) && !is_agent && !tagged && !flag("isMeta") && !flag("isSidechain") && !flag("isCompactSummary");
            say(if person { Who::Person } else { Who::Program }, words);
        }
    }
}

/// A command such as /clear, which Claude Code stores in tags: its name and what stood behind it.
fn command(words: &str) -> Option<String> {
    let between = |tag: &str| Some(words.split_once(&format!("<{tag}>"))?.1.split_once(&format!("</{tag}>"))?.0.trim().to_string());
    if let Some(shell) = between("bash-input").filter(|_| words.trim_start().starts_with("<bash-input>")) {
        return Some(format!("! {shell}"));
    }
    let name = between("command-name").filter(|_| words.trim_start().starts_with("<command-"))?;
    Some(format!("{name} {}", between("command-args").unwrap_or_default()).trim_end().to_string())
}

fn codex(record: &Value, line: i64, session: &mut Session, person: &mut Told, agent: &mut Told, has_id: &mut bool) {
    let Some(data) = record.get("payload") else { return };
    let said = |who, words: String| Said { line, at: text(record, "timestamp").map(str::to_string), who, text: words };
    let add = |to: &mut Vec<Said>, who, words: String| {
        if !words.trim().is_empty() {
            to.push(said(who, words));
        }
    };
    let words = |value: &Value| value.get("content").or_else(|| value.get("text")).map(utils::extract_text_content).unwrap_or_default();
    match (text(record, "type").unwrap_or_default(), text(data, "type").unwrap_or_default()) {
        // The first head of a file is its own. A second one is of the session it was forked from.
        ("session_meta", _) if !*has_id => {
            *has_id = true;
            session.id = text(data, "id").unwrap_or(&session.id).to_string();
            session.parent = text(data, "parent_thread_id").map(str::to_string);
            session.folder = text(data, "cwd").map(str::to_string);
            session.branch = data.pointer("/git/branch").and_then(Value::as_str).map(str::to_string);
            session.attended = matches!(text(data, "source"), Some("cli" | "vscode")) && session.parent.is_none();
        }
        ("event_msg", "user_message") => add(&mut person.events, Who::Person, text(data, "message").unwrap_or_default().to_string()),
        ("event_msg", "agent_message") => add(&mut agent.events, Who::Agent, text(data, "message").unwrap_or_default().to_string()),
        ("event_msg", "item_completed") => {
            let Some(item) = data.get("item") else { return };
            match text(item, "type") {
                Some("UserMessage") => add(&mut person.items, Who::Person, words(item)),
                Some("AgentMessage") => add(&mut agent.items, Who::Agent, words(item)),
                _ => {}
            }
        }
        ("response_item", "message") => match text(data, "role") {
            // Codex puts what it knows of the machine into messages of the person, in tags.
            Some("user") => {
                let words = words(data);
                let who = if words.trim_start().starts_with('<') { Who::Program } else { Who::Person };
                add(&mut person.answers, who, words)
            }
            Some("assistant") => add(&mut agent.answers, Who::Agent, words(data)),
            _ => {}
        },
        _ => {}
    }
}

fn copilot(record: &Value, line: i64, session: &mut Session) {
    let Some(data) = record.get("data") else { return };
    let mut say = |who, words: Option<&str>| {
        if let Some(words) = words.filter(|words| !words.trim().is_empty()) {
            session.said.push(Said { line, at: text(record, "timestamp").map(str::to_string), who, text: words.to_string() });
        }
    };
    let helper = record.get("agentId").is_some();
    match text(record, "type").unwrap_or_default() {
        "user.message" => say(if data.get("source").is_some() || helper { Who::Program } else { Who::Person }, text(data, "content")),
        "assistant.message" => say(Who::Agent, text(data, "content")),
        "assistant.reasoning" => say(Who::Thought, text(data, "content")),
        "session.start" | "session.resume" | "session.context_changed" => {
            let about = data.get("context").unwrap_or(data);
            session.folder = session.folder.take().or_else(|| text(about, "cwd").map(str::to_string));
            session.branch = text(about, "branch").map(str::to_string).or(session.branch.take());
        }
        _ => {}
    }
}
