//! What the screens and the command line ask of the index.
use crate::cells::BEGIN;
use crate::index::{midnight, spread, wide};
use crate::prices;
use agent_data_readers::calls::{CallsOf, SessionFile};
use agent_data_readers::{detect, utils};
use rusqlite::{Connection, OpenFlags, params};
use std::collections::{BTreeMap, HashMap, HashSet};
use std::io::{Read, Seek, SeekFrom};
use std::path::Path;

#[derive(Clone, Debug, Default)]
pub struct Meta {
    pub s: i64,
    pub key: String,
    pub agent: String,
    pub parent: Option<String>,
    pub helper: bool,
    pub attended: bool,
    pub folder: String,
    pub project: String,
    pub branch: String,
    pub title: String,
    pub path: String,
    pub start: i64,
    pub end: i64,
    pub calls: i64,
    pub failed: i64,
    pub refused: i64,
    pub waited: i64,
    pub spoken: i64,
    pub tokens: [i64; 4],
    /// The one that wrote most of it.
    pub model: String,
    pub cost: Option<f64>,
}

pub fn reader(path: &Path) -> rusqlite::Result<Connection> {
    let db = Connection::open_with_flags(path, OpenFlags::SQLITE_OPEN_READ_WRITE)?;
    db.busy_timeout(std::time::Duration::from_secs(20))?;
    db.execute_batch("pragma query_only=on; pragma cache_size=-65536; pragma mmap_size=4000000000;")?;
    Ok(db)
}

pub fn sessions(db: &Connection) -> rusqlite::Result<Vec<Meta>> {
    let mut ask = db.prepare_cached("select s, key, agent, parent, helper, attended, folder, project, branch, title, path, start, end, calls, failed, refused, waited, spoken, input, output, written, cached, model, cost from sessions order by end desc")?;
    let text = |row: &rusqlite::Row, at| row.get::<_, Option<String>>(at).map(Option::unwrap_or_default);
    ask.query_map([], |row| {
        Ok(Meta {
            s: row.get(0)?, key: text(row, 1)?, agent: text(row, 2)?, parent: row.get(3)?, helper: row.get(4)?, attended: row.get(5)?, folder: text(row, 6)?, project: text(row, 7)?, branch: text(row, 8)?,
            title: text(row, 9)?, path: text(row, 10)?, start: row.get(11)?, end: row.get(12)?, calls: row.get(13)?, failed: row.get(14)?, refused: row.get(15)?, waited: row.get(16)?, spoken: row.get(17)?,
            tokens: [row.get(18)?, row.get(19)?, row.get(20)?, row.get(21)?], model: text(row, 22)?, cost: row.get(23)?,
        })
    })?.collect()
}

/// What stands in the search box: words to find, and filters such as p:shop a:codex d:7.
#[derive(Clone, Debug, Default, PartialEq)]
pub struct Wish {
    pub words: String,
    pub project: Option<String>,
    pub agent: Option<String>,
    pub days: Option<f64>,
    pub is: Vec<String>,
}

const KNOWN: [&str; 5] = ["starred", "live", "failed", "helper", "all"];

impl Wish {
    /// A filter that is none, such as is:fialed.
    pub fn odd(&self) -> Option<&str> {
        self.is.iter().map(String::as_str).find(|one| !KNOWN.iter().any(|name| name.starts_with(one) || one.strip_suffix('s') == Some(name)))
    }

    /// Whether it is only signs, which the index does not know.
    pub fn signs(&self) -> bool {
        !self.words.trim().is_empty() && !self.words.contains(char::is_alphanumeric)
    }

    pub fn read(text: &str) -> Wish {
        let (mut wish, mut words, mut quoted) = (Wish::default(), Vec::new(), false);
        for part in text.split(' ') {
            let open = quoted;
            quoted ^= part.matches('"').count() % 2 == 1;
            let low = part.to_lowercase();
            match low.split_once(':') {
                Some(("p" | "project", value)) if !open && !value.is_empty() => wish.project = Some(value.to_string()),
                Some(("a" | "agent", value)) if !open && !value.is_empty() => wish.agent = Some(value.to_string()),
                Some(("d" | "days" | "since", value)) if !open && days(value).is_some() => wish.days = days(value),
                Some(("is", value)) if !open && !value.is_empty() => wish.is.push(value.to_string()),
                Some(("p" | "a" | "d" | "is" | "project" | "agent" | "days" | "since", "")) if !open => {}
                _ => words.push(part),
            }
        }
        wish.words = words.join(" ").trim_start().to_string();
        wish
    }

    pub fn has(&self, what: &str) -> bool {
        self.is.iter().any(|one| what.starts_with(one.as_str()) || one.strip_suffix('s') == Some(what))
    }

    pub fn takes(&self, meta: &Meta, now: i64) -> bool {
        self.project.as_ref().is_none_or(|project| meta.project.to_lowercase().contains(project))
            && self.agent.as_ref().is_none_or(|agent| meta.agent.starts_with(agent.as_str()))
            && self.days.is_none_or(|days| meta.end >= now - (days * 86_400_000.0) as i64)
            && (!self.has("failed") || meta.failed > 0)
    }

    /// Whether a session belongs in the list. Runs without a person are many and rarely what one looks for, so they
    /// are there only if something in them was found, or if they are asked for.
    pub fn lists(&self, meta: &Meta, found: Option<bool>, starred: bool, live: bool) -> bool {
        self.marked(meta, starred, live) && found.unwrap_or(self.has("all") || meta.attended && !meta.helper || live || ["starred", "live", "helper"].iter().any(|name| self.has(name)))
    }

    pub fn marked(&self, meta: &Meta, starred: bool, live: bool) -> bool {
        self.odd().is_none() && [("starred", starred), ("live", live), ("helper", meta.helper)].iter().all(|(name, is)| !self.has(name) || *is)
    }

    /// The words as the full-text index wants them, and in small letters to light them up.
    pub fn query(&self) -> Option<(String, Vec<String>)> {
        let (mut parts, mut lit) = (Vec::new(), Vec::new());
        let done = self.words.ends_with([' ', '"']);
        for (n, piece) in self.words.split('"').enumerate() {
            // Between quotes the words stand together. Outside, each has to be there somewhere.
            let groups: Vec<&str> = if n % 2 == 1 { vec![piece] } else { piece.split_whitespace().collect() };
            for group in groups {
                let tokens: Vec<String> = spread(group).split(|c: char| !c.is_alphanumeric()).filter(|token| !token.is_empty()).map(str::to_lowercase).collect();
                if !tokens.is_empty() {
                    parts.push(format!("\"{}\"", tokens.join(" ")));
                    lit.push(format!("{BEGIN}{}", group.trim().to_lowercase()));
                }
            }
        }
        // The word that is still being typed matches all that begin so. One letter would match half of everything.
        match parts.last_mut() {
            Some(last) if !done && last.trim_matches('"').rsplit(' ').next().is_some_and(|token| token.chars().count() > 1) => last.push('*'),
            Some(last) if last.trim_end_matches('"').ends_with(wide) => {}
            Some(_) if !done => {
                parts.pop();
            }
            _ => {}
        }
        (!parts.is_empty()).then(|| (parts.join(" "), lit))
    }
}

fn days(text: &str) -> Option<f64> {
    let (number, times) = match text.chars().last()? {
        'h' => (&text[..text.len() - 1], 1.0 / 24.0),
        'd' => (&text[..text.len() - 1], 1.0),
        'w' => (&text[..text.len() - 1], 7.0),
        'm' => (&text[..text.len() - 1], 30.0),
        _ => (text, 1.0),
    };
    number.parse::<f64>().ok().filter(|n| n.is_finite() && *n >= 0.0).map(|n| n * times)
}

/// What was found in one session: how often, and the newest place.
#[derive(Clone, Copy, Debug)]
pub struct Hit {
    pub count: usize,
    pub id: i64,
    pub line: i64,
}

/// Finds, newest first, until enough is found. The second value says whether that was all.
pub fn find(db: &Connection, query: &str, takes: &dyn Fn(i64) -> bool, most: usize, stop: &dyn Fn() -> bool) -> rusqlite::Result<(HashMap<i64, Hit>, bool)> {
    let mut found: HashMap<i64, Hit> = HashMap::new();
    let mut ask = db.prepare_cached("select w.rowid, ifnull(c.s, t.s), ifnull(c.line, t.line) from words w left join calls c on c.id = w.rowid left join said t on t.id = w.rowid where w.words match ? order by w.rowid desc")?;
    let (mut rows, mut count, mut seen) = (ask.query([query])?, 0, 0usize);
    while let Some(row) = rows.next()? {
        seen += 1;
        if seen % 256 == 0 && stop() {
            return Ok((found, false));
        }
        let Some(s) = row.get::<_, Option<i64>>(1)? else { continue };
        if !takes(s) {
            continue;
        }
        let (id, line) = (row.get(0)?, row.get(2)?);
        found.entry(s).and_modify(|hit| hit.count += 1).or_insert(Hit { count: 1, id, line });
        count += 1;
        if count >= most {
            return Ok((found, false));
        }
    }
    Ok((found, true))
}

/// One thing in a session, in the order of its file.
#[derive(Clone, Debug)]
pub enum Item {
    Said { id: i64, line: i64, who: i64, at: i64, text: String },
    Call(Call),
}

#[derive(Clone, Debug, Default)]
pub struct Call {
    pub id: i64,
    pub line: i64,
    pub at: i64,
    pub ms: Option<i64>,
    pub tool: String,
    pub what: String,
    pub outcome: String,
    pub by: Option<String>,
    pub wait: Option<String>,
    pub size: i64,
    pub use_id: Option<String>,
    pub place: (i64, i64),
}

const CALL: &str = "select id, line, at, ms, tool, what, outcome, by, wait, size, use_id, place, length from calls";

fn call(row: &rusqlite::Row) -> rusqlite::Result<Call> {
    Ok(Call {
        id: row.get(0)?, line: row.get(1)?, at: row.get(2)?, ms: row.get(3)?, tool: row.get::<_, Option<String>>(4)?.unwrap_or_else(|| "permission".into()), what: row.get(5)?, outcome: row.get(6)?, by: row.get(7)?,
        wait: row.get(8)?, size: row.get(9)?, use_id: row.get(10)?, place: (row.get(11)?, row.get(12)?),
    })
}

pub fn items(db: &Connection, s: i64) -> rusqlite::Result<Vec<Item>> {
    let mut all: Vec<(i64, i64, Item)> = Vec::new();
    let mut ask = db.prepare_cached("select id, line, who, at, text from said where s=?")?;
    for one in ask.query_map([s], |row| Ok(Item::Said { id: row.get(0)?, line: row.get(1)?, who: row.get(2)?, at: row.get(3)?, text: row.get(4)? }))? {
        let one = one?;
        if let Item::Said { id, line, .. } = &one {
            all.push((*line, *id, one));
        }
    }
    let mut ask = db.prepare_cached(&format!("{CALL} where s=?"))?;
    for one in ask.query_map([s], call)? {
        let one = one?;
        all.push((one.line, one.id, Item::Call(one)));
    }
    all.sort_by_key(|(line, id, _)| (*line, *id));
    Ok(all.into_iter().map(|(_, _, item)| item).collect())
}

/// The item with this id.
pub fn item(db: &Connection, id: i64) -> Option<Item> {
    let said = db.query_row("select id, line, who, at, text from said where id=?", [id], |row| Ok(Item::Said { id: row.get(0)?, line: row.get(1)?, who: row.get(2)?, at: row.get(3)?, text: row.get(4)? }));
    said.ok().or_else(|| db.query_row(&format!("{CALL} where id=?"), [id], call).ok().map(Item::Call))
}

/// All that a call printed, from the session's own file.
pub fn output(meta: &Meta, call: &Call) -> Result<String, String> {
    if call.place.1 == 0 {
        return Ok(String::new());
    }
    let read = || -> std::io::Result<Vec<u8>> {
        let mut file = std::fs::File::open(&meta.path)?;
        file.seek(SeekFrom::Start(call.place.0 as u64))?;
        let mut raw = vec![0; call.place.1 as usize];
        file.read_exact(&mut raw)?;
        Ok(raw)
    };
    let raw = read().map_err(|error| format!("the session's file can't be read: {error}"))?;
    let record = utils::record(&raw).ok_or("the session's file has changed")?;
    let file = SessionFile { provider: detect::parse_source(&meta.agent), session_id: String::new(), is_agent: false, path: Default::default() };
    CallsOf::output_in(&file, call.use_id.as_deref().unwrap_or_default(), &record).ok_or_else(|| "the session's file has changed".into())
}

/// The numbers of the screens insights and usage, for some of the sessions and since a day.
#[derive(Default, Debug)]
pub struct Facts {
    pub sessions: i64,
    pub helpers: i64,
    pub calls: i64,
    pub failed: i64,
    pub refused: i64,
    pub waited: i64,
    pub days: BTreeMap<i64, [i64; 3]>,
    pub bad: BTreeMap<i64, i64>,
    pub hours: HashMap<(i64, i64), i64>,
    pub projects: Vec<(String, i64, i64)>,
    pub tools: Vec<(String, i64, i64)>,
    pub fails: Vec<(String, String, i64)>,
    pub waits: Vec<(String, i64, i64)>,
    pub tokens: [i64; 4],
    pub cost: f64,
    pub unpriced: i64,
    pub cost_days: BTreeMap<i64, [f64; 3]>,
    pub models: Vec<(String, [i64; 4], Option<f64>)>,
    pub spenders: Vec<(String, [i64; 4], f64)>,
}

pub fn lane(agent: &str) -> usize {
    match agent {
        "codex" => 1,
        "copilot" => 2,
        _ => 0,
    }
}

pub fn facts(db: &Connection, metas: &[Meta], takes: &dyn Fn(&Meta) -> bool, since: i64) -> rusqlite::Result<Facts> {
    let mut facts = Facts::default();
    let chosen: HashMap<i64, &Meta> = metas.iter().filter(|meta| takes(meta)).map(|meta| (meta.s, meta)).collect();
    let since_ms = if since > 0 { midnight(since) } else { 0 };
    for meta in chosen.values().filter(|meta| meta.end >= since_ms) {
        *(if meta.helper { &mut facts.helpers } else { &mut facts.sessions }) += 1;
    }
    let (mut projects, mut tools, mut fails, mut waits) = (HashMap::<&str, (i64, i64)>::new(), HashMap::<String, (i64, i64)>::new(), HashMap::<(String, String), i64>::new(), HashMap::<String, (i64, i64)>::new());
    let mut ask = db.prepare_cached("select s, day, tool, outcome, wait, count(*), ifnull(sum(ms), 0) from calls where copy=0 and day>=? group by s, day, tool, outcome, wait")?;
    let mut rows = ask.query([since])?;
    while let Some(row) = rows.next()? {
        let Some(meta) = chosen.get(&row.get(0)?) else { continue };
        let (day, tool, outcome, wait, n, ms) = (row.get::<_, i64>(1)?, row.get::<_, Option<String>>(2)?.unwrap_or("permission".into()), row.get::<_, String>(3)?, row.get::<_, Option<String>>(4)?, row.get::<_, i64>(5)?, row.get::<_, i64>(6)?);
        let bad = if outcome == "failed" { n } else { 0 };
        facts.calls += n;
        facts.failed += bad;
        facts.refused += if outcome == "refused" { n } else { 0 };
        facts.days.entry(day).or_default()[lane(&meta.agent)] += n;
        *facts.bad.entry(day).or_default() += bad;
        for (n_, bad_) in [projects.entry(meta.project.as_str()).or_default(), tools.entry(tool).or_default()] {
            *n_ += n;
            *bad_ += bad;
        }
        if let Some(wait) = wait {
            facts.waited += ms;
            let one = waits.entry(wait).or_default();
            *one = (one.0 + ms, one.1 + n);
        }
    }
    let mut ask = db.prepare_cached("select s, tool, what from calls where outcome='failed' and copy=0 and day>=?")?;
    let mut rows = ask.query([since])?;
    while let Some(row) = rows.next()? {
        let Some(meta) = chosen.get(&row.get(0)?) else { continue };
        let tool = row.get::<_, Option<String>>(1)?.unwrap_or_default();
        let what: String = row.get(2)?;
        *fails.entry((failing(&tool, &what), meta.agent.clone())).or_default() += 1;
    }
    let mut ask = db.prepare_cached("select s, at from said where who=0 and at>=?")?;
    let mut rows = ask.query([since_ms])?;
    while let Some(row) = rows.next()? {
        if chosen.contains_key(&row.get(0)?) {
            let (day, hour) = crate::index::day_hour(row.get(1)?);
            *facts.hours.entry(((day + 3).rem_euclid(7), hour)).or_default() += 1;
        }
    }
    let (mut models, mut spenders) = (HashMap::<String, ([i64; 4], Option<f64>)>::new(), HashMap::<&str, ([i64; 4], f64)>::new());
    let mut ask = db.prepare_cached("select s, day, model, sum(input), sum(output), sum(written), sum(cached), sum(long) from used where copy=0 and day>=? group by s, day, model")?;
    let mut rows = ask.query([since])?;
    while let Some(row) = rows.next()? {
        let Some(meta) = chosen.get(&row.get(0)?) else { continue };
        let (day, model, tokens) = (row.get::<_, i64>(1)?, row.get::<_, Option<String>>(2)?.unwrap_or_default(), [row.get(3)?, row.get(4)?, row.get(5)?, row.get(6)?]);
        let cost = prices::cost(&model, tokens, row.get(7)?);
        if tokens == [0; 4] {
            continue;
        }
        facts.cost += cost.unwrap_or(0.0);
        facts.unpriced += if cost.is_none() { tokens.iter().sum::<i64>() } else { 0 };
        facts.cost_days.entry(day).or_default()[lane(&meta.agent)] += cost.unwrap_or(0.0);
        let one = models.entry(prices::name(&model)).or_insert(([0; 4], None));
        let two = spenders.entry(meta.project.as_str()).or_default();
        for (at, n) in tokens.iter().enumerate() {
            facts.tokens[at] += n;
            one.0[at] += n;
            two.0[at] += n;
        }
        if let Some(cost) = cost {
            one.1 = Some(one.1.unwrap_or(0.0) + cost);
            two.1 += cost;
        }
    }
    let top = |map: HashMap<String, (i64, i64)>| {
        let mut all: Vec<_> = map.into_iter().map(|(name, (a, b))| (name, a, b)).collect();
        all.sort_by(|a, b| b.1.cmp(&a.1).then_with(|| a.0.cmp(&b.0)));
        all
    };
    facts.projects = top(projects.into_iter().map(|(name, n)| (name.to_string(), n)).collect());
    facts.tools = top(tools);
    facts.waits = top(waits);
    facts.fails = fails.into_iter().map(|((what, agent), n)| (what, agent, n)).collect();
    facts.fails.sort_by(|a, b| b.2.cmp(&a.2).then_with(|| (&a.0, &a.1).cmp(&(&b.0, &b.1))));
    facts.models = models.into_iter().map(|(name, (tokens, cost))| (name, tokens, cost)).collect();
    facts.models.sort_by(|a, b| b.2.unwrap_or(0.0).total_cmp(&a.2.unwrap_or(0.0)).then_with(|| b.1[1].cmp(&a.1[1])));
    facts.spenders = spenders.into_iter().map(|(name, (tokens, cost))| (name.to_string(), tokens, cost)).collect();
    facts.spenders.sort_by(|a, b| b.2.total_cmp(&a.2).then_with(|| a.0.cmp(&b.0)));
    Ok(facts)
}

/// What failed, in two words: the program and what it was to do, or the tool.
fn failing(tool: &str, what: &str) -> String {
    if !matches!(tool, "Bash" | "bash" | "command" | "exec_command" | "shell" | "exec") {
        return tool.to_string();
    }
    // The way there says nothing about what failed.
    let mut what = what.trim_start();
    while let Some(rest) = what.strip_prefix("cd ") {
        what = rest.find([';', '&', '\n']).map_or("", |at| rest[at..].trim_start_matches([';', '&', '\n', ' ']));
    }
    let mut words = what.split_whitespace().skip_while(|word| word.contains('=') && !word.starts_with('-'));
    let Some(program) = words.next() else { return tool.to_string() };
    let program = program.trim_matches(['"', '\'', '(', ')', ';']).rsplit('/').next().unwrap_or(program);
    let next = words.find(|word| !word.starts_with('-') || *word == "-m").unwrap_or("");
    let plain = |word: &str| !word.is_empty() && word.len() < 20 && word.chars().all(|c| c.is_ascii_lowercase() || c == '-' || c == '_');
    match program {
        "git" | "make" | "cargo" | "npm" | "pnpm" | "go" | "gh" | "docker" | "kubectl" | "uv" | "ph" | "python3" | "python" if next == "-m" || plain(next) => format!("{program} {next}"),
        _ => program.to_string(),
    }
}

/// Sessions with a star. They are his, not a copy of something, so they are kept apart from the index.
pub fn stars(path: &Path) -> HashSet<String> {
    std::fs::read_to_string(path).unwrap_or_default().lines().map(str::to_string).collect()
}

pub fn star(path: &Path, key: &str, on: bool) -> std::io::Result<()> {
    // A file that can't be read isn't an empty one, and the stars in it would be written over.
    let mut all: HashSet<String> = match std::fs::read_to_string(path) {
        Ok(text) => text.lines().map(str::to_string).collect(),
        Err(error) if error.kind() == std::io::ErrorKind::NotFound => HashSet::new(),
        Err(error) => return Err(error),
    };
    if on { all.insert(key.to_string()); } else { all.remove(key); }
    let mut lines: Vec<_> = all.into_iter().collect();
    lines.sort();
    std::fs::create_dir_all(path.parent().unwrap_or(Path::new(".")))?;
    let new = path.with_extension("new");
    std::fs::write(&new, lines.iter().map(|line| format!("{line}\n")).collect::<String>())?;
    std::fs::rename(new, path)
}

pub fn version(db: &Connection) -> i64 {
    db.query_row("pragma data_version", params![], |row| row.get(0)).unwrap_or(0)
}
