//! The index: one SQLite file with every session, call and answer, and a full-text index over what was said, run and printed.
//! What a tool printed is not stored again. A call knows where its result stands in the session's file.
use agent_data_readers::calls::{CallRow, SessionFile, session_files};
use agent_data_readers::session::{self, Session, Who};
use agent_data_readers::usage::UsageRow;
use rusqlite::{Connection, OptionalExtension, params};
use std::collections::HashMap;
use std::os::unix::fs::{DirBuilderExt, MetadataExt, PermissionsExt};
use std::path::{Path, PathBuf};
use std::sync::atomic::{AtomicUsize, Ordering};
use std::sync::mpsc::{RecvTimeoutError, sync_channel};
use std::time::{Duration, Instant};

/// Rises with every change of the tables, of how something is read, and of the prices, since costs are stored.
const VERSION: i64 = 3;
/// Says that a database is an index of ours, so that no other file is ever taken for one.
const OURS: i64 = 0x5e55_1045;
const SCHEMA: &str = "
create table files(path text primary key, size int, mtime int, lines int, tail int, s int) without rowid;
create table sessions(s integer primary key autoincrement, key text, agent text, parent text, helper int, attended int, folder text, project text, branch text, title text, path text,
  start int, end int, calls int, failed int, refused int, waited int, spoken int, input int, output int, written int, cached int, model text, cost real);
create table said(id integer primary key, s int, line int, who int, at int, text text);
create table calls(id integer primary key, s int, line int, at int, ms int, day int, hour int, tool text, what text, outcome text, by text, wait text, size int, use_id text, place int, length int, copy int);
create table used(id integer primary key, answer text, s int, day int, model text, input int, output int, written int, cached int, long int, copy int, unique(answer, s));
create index said_s on said(s, line); create index calls_s on calls(s, line); create index used_s on used(s); create index calls_use on calls(use_id); create index sessions_key on sessions(key); create index calls_day on calls(copy, day, s, tool, outcome, wait, ms); create index said_at on said(who, at, s);
create virtual table words using fts5(text, content='', contentless_delete=1, prefix='2 3');
";
/// Item ids fall for what is read the first time and rise for what comes later, so the highest is always about the newest.
const MIDDLE: i64 = 1 << 40;

/// The usual folders of the agents, or those that are named.
pub struct Homes(pub Vec<(&'static str, PathBuf)>);

pub struct Index {
    pub db: Connection,
    homes: Homes,
    hot: Vec<Found>,
    last_scan: Option<Instant>,
    /// The files that could not be read the last time. They are tried again.
    pub unread: Vec<String>,
}

struct Found {
    file: SessionFile,
    path: String,
    size: i64,
    mtime: i64,
    id: (u64, u64),
}

#[derive(Default, Debug, Clone, Copy)]
pub struct Progress {
    pub done: usize,
    pub all: usize,
}

/// What is wrong with an index, and what helps.
pub fn trouble(path: &Path, error: rusqlite::Error) -> String {
    let path = path.display();
    match error {
        rusqlite::Error::InvalidParameterName(why) => format!("{path}: {why}. Give another file with --index"),
        rusqlite::Error::SqliteFailure(code, _) if matches!(code.code, rusqlite::ErrorCode::NotADatabase | rusqlite::ErrorCode::DatabaseCorrupt) => format!("{path} is no index, or it is damaged. If it is the index, delete it: it is made again"),
        error => format!("the index {path}: {error}"),
    }
}

pub fn open(path: &Path) -> rusqlite::Result<Connection> {
    if let Some(folder) = path.parent() {
        let _ = std::fs::DirBuilder::new().recursive(true).mode(0o700).create(folder);
    }
    let db = Connection::open(path)?;
    let _ = std::fs::set_permissions(path, std::fs::Permissions::from_mode(0o600));
    db.busy_timeout(Duration::from_secs(20))?;
    // Another viewer that starts at the same moment makes this one fail, and SQLite does not wait for it here as busy_timeout says. So it is tried again.
    let began = Instant::now();
    while let Err(error) = db.execute_batch("pragma journal_mode=wal") {
        let busy = matches!(error.sqlite_error_code(), Some(rusqlite::ErrorCode::DatabaseBusy | rusqlite::ErrorCode::DatabaseLocked));
        if !busy || began.elapsed() > Duration::from_secs(20) {
            return Err(error);
        }
        std::thread::sleep(Duration::from_millis(10));
    }
    db.execute_batch("pragma synchronous=off; pragma cache_size=-65536; pragma temp_store=memory;")?;
    Ok(db)
}

/// Only an empty file or an index is written to. Another file is not even opened for writing.
fn is_ours(path: &Path) -> rusqlite::Result<()> {
    if !std::fs::metadata(path).is_ok_and(|about| about.len() > 0) {
        return Ok(());
    }
    let db = Connection::open_with_flags(path, rusqlite::OpenFlags::SQLITE_OPEN_READ_ONLY)?;
    db.busy_timeout(Duration::from_secs(20))?;
    let ours: i64 = db.query_row("pragma application_id", [], |row| row.get(0))?;
    let tables: i64 = db.query_row("select count(*) from sqlite_master", [], |row| row.get(0))?;
    if ours == OURS || tables == 0 { Ok(()) } else { Err(rusqlite::Error::InvalidParameterName("this is a database of another program".into())) }
}

impl Index {
    pub fn new(path: &Path, homes: Homes) -> rusqlite::Result<Index> {
        is_ours(path)?;
        let mut db = open(path)?;
        // A lock first: two viewers can start at the same moment.
        let tx = db.transaction_with_behavior(rusqlite::TransactionBehavior::Immediate)?;
        let version: i64 = tx.query_row("pragma user_version", [], |row| row.get(0))?;
        if version != VERSION {
            // It is only a copy, so another version of it is thrown away and read again.
            for table in ["files", "sessions", "said", "calls", "used", "words"] {
                tx.execute_batch(&format!("drop table if exists {table}"))?;
            }
            tx.execute_batch(SCHEMA)?;
            tx.pragma_update(None, "user_version", VERSION)?;
            tx.pragma_update(None, "application_id", OURS)?;
        }
        tx.commit()?;
        Ok(Index { db, homes, hot: Vec::new(), last_scan: None, unread: Vec::new() })
    }

    fn scan(&mut self) -> Vec<Found> {
        // All files are looked for now and then. In between, only those that changed lately are looked at.
        if self.last_scan.is_some_and(|at| at.elapsed() < Duration::from_secs(15)) {
            let look = |found: &Found| look_at(&found.file);
            return self.hot.iter().filter_map(look).collect();
        }
        self.last_scan = Some(Instant::now());
        self.homes.0.iter().flat_map(|(agent, base)| session_files(base, Some(agent))).filter_map(|file| look_at(&file)).filter({
            // A link to a file, or to its folder, is not another session.
            let mut seen = std::collections::HashSet::new();
            move |one| seen.insert(one.id)
        }).collect()
    }

    /// Reads what is new. tell() hears how far it is, and stops it by saying false.
    pub fn refresh(&mut self, threads: usize, tell: &mut dyn FnMut(Progress) -> bool) -> rusqlite::Result<usize> {
        let whole = self.last_scan.is_none_or(|at| at.elapsed() >= Duration::from_secs(15));
        let found = self.scan();
        let mut known: HashMap<String, (i64, i64, i64)> = HashMap::new();
        {
            let mut ask = self.db.prepare_cached("select path, size, mtime, lines from files")?;
            let mut rows = ask.query([])?;
            while let Some(row) = rows.next()? {
                known.insert(row.get(0)?, (row.get(1)?, row.get(2)?, row.get(3)?));
            }
        }
        if whole {
            let there: std::collections::HashSet<&str> = found.iter().map(|one| one.path.as_str()).collect();
            let gone: Vec<String> = known.keys().filter(|path| !there.contains(path.as_str())).cloned().collect();
            if !gone.is_empty() {
                let tx = self.db.transaction()?;
                for path in &gone {
                    forget(&tx, path)?;
                }
                tx.commit()?;
            }
            let day_ago = std::time::SystemTime::now().duration_since(std::time::UNIX_EPOCH).map_or(0, |now| now.as_millis() as i64) - 86_400_000;
            self.hot = found.iter().filter(|one| one.mtime > day_ago).map(Found::again).collect();
        }
        self.unread.clear();
        let first = known.is_empty();
        let mut new: Vec<Found> = found.into_iter().filter(|one| known.get(&one.path).is_none_or(|(size, mtime, _)| (*size, *mtime) != (one.size, one.mtime))).collect();
        new.sort_by_key(|one| -one.mtime);
        if new.is_empty() {
            return Ok(0);
        }
        let (all, next, stop) = (new.len(), AtomicUsize::new(0), AtomicUsize::new(0));
        let mut done = 0;
        let (send, receive) = sync_channel::<(usize, Option<Session>)>(threads);
        std::thread::scope(|scope| -> rusqlite::Result<()> {
            for _ in 0..threads.min(all) {
                let (send, next, new, stop) = (send.clone(), &next, &new, &stop);
                scope.spawn(move || {
                    while stop.load(Ordering::Relaxed) == 0 {
                        let at = next.fetch_add(1, Ordering::Relaxed);
                        let Some(one) = new.get(at) else { break };
                        // One strange file must not end the reading of all others.
                        let read = std::panic::catch_unwind(|| session::read(&one.file)).unwrap_or_else(|_| Some(Session::default()));
                        if send.send((at, read)).is_err() {
                            break;
                        }
                    }
                });
            }
            drop(send);
            let mut batch: Vec<(usize, Option<Session>)> = Vec::new();
            let (mut weight, mut since) = (0usize, Instant::now());
            loop {
                let got = receive.recv_timeout(Duration::from_millis(200));
                let ended = matches!(got, Err(RecvTimeoutError::Disconnected));
                if let Ok(one) = got {
                    weight += one.1.as_ref().map_or(0, |session| session.calls.iter().map(|call| call.output.as_ref().map_or(0, String::len) + 200).sum::<usize>());
                    batch.push(one);
                }
                if !batch.is_empty() && (ended || weight > 32 << 20 || since.elapsed() > Duration::from_millis(if done == 0 { 300 } else { 1500 })) {
                    done += batch.len();
                    let written = self.write(&new, &known, std::mem::take(&mut batch), first);
                    if written.is_err() || !tell(Progress { done, all }) {
                        stop.store(1, Ordering::Relaxed);
                        // The readers wait to hand over what they have, so it is taken until they see the sign.
                        while receive.recv().is_ok() {}
                        return written;
                    }
                    (weight, since) = (0, Instant::now());
                }
                if ended {
                    return Ok(());
                }
            }
        })?;
        Ok(done - self.unread.len())
    }

    fn write(&mut self, new: &[Found], known: &HashMap<String, (i64, i64, i64)>, batch: Vec<(usize, Option<Session>)>, first: bool) -> rusqlite::Result<()> {
        let tx = self.db.transaction_with_behavior(rusqlite::TransactionBehavior::Immediate)?;
        let count: i64 = batch.iter().filter_map(|(_, session)| session.as_ref()).map(|session| (session.said.len() + session.calls.len()) as i64).sum();
        // The full-text index likes ids that rise, so a batch rises within itself also where batches fall.
        let mut id = if first {
            tx.query_row("select min((select ifnull(min(id), ?1) from said), (select ifnull(min(id), ?1) from calls))", [MIDDLE], |row| row.get::<_, i64>(0))? - count - 1
        } else {
            tx.query_row("select max((select ifnull(max(id), ?1) from said), (select ifnull(max(id), ?1) from calls))", [MIDDLE], |row| row.get(0))?
        };
        // Within a batch too the newest comes last.
        for (at, session) in batch.into_iter().rev() {
            let one = &new[at];
            match session {
                Some(session) if !(session.said.is_empty() && session.calls.is_empty() && session.usage.is_empty()) => {
                    let lines = known.get(&one.path).filter(|(size, _, lines)| *size <= one.size && *lines <= session.lines).map(|(size, _, lines)| (*size, *lines));
                    // Files only grow. If what stood at the old end is not there any more, the file was written anew.
                    let before = || tx.query_row("select tail from files where path=?", [&one.path], |row| row.get::<_, i64>(0)).ok();
                    let lines = lines.filter(|(size, _)| before() == Some(tail(&one.path, *size))).map(|(_, lines)| lines);
                    put(&tx, one, session, lines, &mut id)?;
                }
                None => self.unread.push(one.path.clone()),
                // Nothing in it for a person to see. It is noted, so that it is not read again.
                Some(_) => {
                    forget(&tx, &one.path)?;
                    tx.execute("insert or replace into files values(?,?,?,0,0,null)", params![one.path, one.size, one.mtime])?;
                }
            }
        }
        tx.commit()
    }
}

impl Found {
    fn again(&self) -> Found {
        Found { file: SessionFile { provider: self.file.provider, session_id: self.file.session_id.clone(), is_agent: self.file.is_agent, path: self.file.path.clone() }, path: self.path.clone(), ..*self }
    }
}

fn look_at(file: &SessionFile) -> Option<Found> {
    let about = std::fs::metadata(&file.path).ok().filter(|about| about.is_file())?;
    let copy = SessionFile { provider: file.provider, session_id: file.session_id.clone(), is_agent: file.is_agent, path: file.path.clone() };
    Some(Found { path: file.path.to_string_lossy().into_owned(), size: about.len() as i64, mtime: about.mtime() * 1000 + about.mtime_nsec() / 1_000_000, id: (about.dev(), about.ino()), file: copy })
}

/// A number for the last bytes before a place in a file.
fn tail(path: &str, end: i64) -> i64 {
    use std::hash::Hasher;
    let from = (end - 4096).max(0);
    let mut raw = vec![0; (end - from) as usize];
    let read = std::fs::File::open(path).and_then(|file| std::os::unix::fs::FileExt::read_exact_at(&file, &mut raw, from as u64));
    let mut hasher = std::hash::DefaultHasher::new();
    hasher.write(&raw);
    if read.is_ok() { (hasher.finish() >> 1) as i64 } else { -1 }
}

fn forget(tx: &Connection, path: &str) -> rusqlite::Result<()> {
    if let Some(s) = tx.query_row("select s from files where path=?", [path], |row| row.get::<_, Option<i64>>(0)).optional()?.flatten() {
        empty(tx, s)?;
        tx.execute("delete from sessions where s=?", [s])?;
    }
    tx.execute("delete from files where path=?", [path])?;
    Ok(())
}

fn empty(tx: &Connection, s: i64) -> rusqlite::Result<()> {
    tx.execute("delete from words where rowid in (select id from said where s=?1 union all select id from calls where s=?1)", [s])?;
    // What a forked session has too counts there from now on.
    for (table, name) in [("calls", "use_id"), ("used", "answer")] {
        tx.execute(&format!("update {table} set copy=0 where id in (select min(o.id) from {table} c join {table} o on o.{name}=c.{name} and o.s<>c.s where c.s=? and c.copy=0 group by c.{name})"), [s])?;
    }
    for table in ["said", "calls", "used"] {
        tx.execute(&format!("delete from {table} where s=?"), [s])?;
    }
    Ok(())
}

/// Writes a session. With lines, everything up to that line is in the index already.
fn put(tx: &Connection, one: &Found, mut session: Session, lines: Option<i64>, id: &mut i64) -> rusqlite::Result<()> {
    let s: Option<i64> = tx.query_row("select s from files where path=?", [&one.path], |row| row.get::<_, Option<i64>>(0)).optional()?.flatten();
    let s = match s {
        Some(s) => s,
        // A number is never given twice, since a viewer can have a session open that is gone.
        None => tx.query_row("select ifnull(max(seq), 0) + 1 from sqlite_sequence where name='sessions'", [], |row| row.get(0))?,
    };
    let mut lines = lines.unwrap_or(0);
    if lines > 0 {
        // Codex can tell an old message in a better record later. Then the old part is not what is stored, and all is written anew.
        let stored: (i64, i64) = tx.query_row("select (select count(*) from said where s=?1), (select count(*) from calls where s=?1)", [s], |row| Ok((row.get(0)?, row.get(1)?)))?;
        let read = (session.said.iter().filter(|said| said.line <= lines).count() as i64, session.calls.iter().filter(|call| call.line_number <= lines).count() as i64);
        lines = if stored == read { lines } else { 0 };
    }
    if lines == 0 {
        empty(tx, s)?;
    }
    let (mut start, mut end) = (i64::MAX, 0);
    let mut times = |at: i64| {
        if at > 0 {
            (start, end) = (start.min(at), end.max(at));
        }
    };
    // What has no time of its own gets that of what stood before it.
    let dated = |text: Option<&str>, before: &mut i64| {
        *before = text.and_then(millis).filter(|at| *at > 0).unwrap_or(if *before > 0 { *before } else { one.mtime });
        *before
    };
    let title = session.title.take().filter(|title| !title.trim().is_empty()).or_else(|| {
        let first = |who| session.said.iter().find(|said| said.who == who).map(|said| line_of(&said.text, 300));
        first(Who::Person).or_else(|| first(Who::Program)).or_else(|| first(Who::Agent))
    });
    let (mut spoken, mut before) = (0, 0);
    {
        let mut said_in = tx.prepare_cached("insert into said values(?,?,?,?,?,?)")?;
        let mut words_in = tx.prepare_cached("insert into words(rowid, text) values(?,?)")?;
        for said in &session.said {
            let at = dated(said.at.as_deref(), &mut before);
            times(at);
            spoken += (said.who == Who::Person) as i64;
            if said.line > lines {
                *id += 1;
                said_in.execute(params![*id, s, said.line, said.who as i64, at, said.text])?;
                words_in.execute(params![*id, spread(&said.text)])?;
            }
        }
    }
    let (mut failed, mut refused, mut waited, mut before) = (0, 0, 0, 0);
    let root = root_of(session.folder.as_deref().unwrap_or(""));
    {
        let mut call_in = tx.prepare_cached("insert into calls values(?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)")?;
        let mut copy = tx.prepare_cached("select 1 from calls where use_id=? and s<>? limit 1")?;
        let mut words_in = tx.prepare_cached("insert into words(rowid, text) values(?,?)")?;
        let mut open = tx.prepare_cached("select id, outcome, place, copy from calls where s=? and line=? and use_id is ?")?;
        for call in &session.calls {
            let begin = dated(call.started_at.as_deref(), &mut before);
            let took = call.ended_at.as_deref().and_then(millis).map(|end| (end - begin).max(0));
            times(begin);
            times(begin + took.unwrap_or(0));
            let what = what(call);
            let wait = wait(call, &what);
            failed += (call.outcome == "failed") as i64;
            refused += (call.outcome == "refused") as i64;
            waited += if wait.is_some() { took.unwrap_or(0) } else { 0 };
            let (place, length) = call.result_line.and_then(|line| session.places.get(&line)).copied().unwrap_or((0, 0));
            let mut known = None;
            if call.line_number <= lines {
                // Known already. Only a call whose end is told since, or told better, is written again.
                let old: Option<(i64, String, i64, bool)> = open.query_row(params![s, call.line_number, call.tool_use_id], |row| Ok((row.get(0)?, row.get(1)?, row.get(2)?, row.get(3)?))).optional()?;
                let Some((old, _, _, copied)) = old.filter(|(_, outcome, at, _)| outcome != call.outcome || *at != place as i64) else { continue };
                tx.execute("delete from words where rowid=?", [old])?;
                tx.execute("delete from calls where id=?", [old])?;
                known = Some((old, copied));
            }
            let (mine, copied) = match known {
                Some(known) => known,
                None => {
                    *id += 1;
                    (*id, copy.exists(params![call.tool_use_id, s])?)
                }
            };
            let (day, hour) = day_hour(begin);
            let output = call.output.as_deref().unwrap_or("");
            call_in.execute(params![mine, s, call.line_number, begin, took, day, hour, call.tool_name.as_deref().map(plain), what, call.outcome, call.refused_by, wait, output.len() as i64, call.tool_use_id, place as i64, length as i64, copied])?;
            words_in.execute(params![mine, spread(&format!("{}\n{}\n{}", call.tool_name.as_deref().unwrap_or(""), what, output))])?;
        }
    }
    let (mut sums, mut cost, mut before) = ([0i64; 4], None, 0);
    let mut models: HashMap<&str, i64> = HashMap::new();
    {
        let mut used_in = tx.prepare_cached("insert into used(answer, s, day, model, input, output, written, cached, long, copy) values(?1,?2,?3,?4,?5,?6,?7,?8,?9,exists(select 1 from used where answer=?1 and s<>?2)) on conflict(answer, s) do update set input=excluded.input, output=excluded.output, written=excluded.written, cached=excluded.cached, long=excluded.long")?;
        for (n, use_) in session.usage.iter().enumerate() {
            let at = dated(use_.timestamp.as_deref(), &mut before);
            times(at);
            for (sum, tokens) in sums.iter_mut().zip(use_.tokens) {
                *sum += tokens;
            }
            *models.entry(use_.model.as_deref().unwrap_or("")).or_default() += use_.tokens[1];
            if let Some(one) = crate::prices::cost(use_.model.as_deref().unwrap_or(""), use_.tokens, use_.long) {
                cost = Some(cost.unwrap_or(0.0) + one);
            }
            used_in.execute(params![answer(use_, &session.id, n), s, day_hour(at).0, use_.model.as_deref().map(plain), use_.tokens[0], use_.tokens[1], use_.tokens[2], use_.tokens[3], use_.long])?;
        }
    }
    let model = models.into_iter().max_by_key(|(_, tokens)| *tokens).map(|(model, _)| plain(model));
    if end == 0 {
        (start, end) = (one.mtime, one.mtime);
    }
    tx.execute(
        "insert or replace into sessions values(?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)",
        params![
            s, plain(&session.id), one.file.provider.name(), session.parent.as_deref().map(plain), session.parent.is_some(), session.attended, session.folder.as_deref().map(plain), plain(project_of(root)), session.branch.as_deref().map(plain), title, one.path,
            start, end, session.calls.len() as i64, failed, refused, waited, spoken, sums[0], sums[1], sums[2], sums[3], model, cost
        ],
    )?;
    tx.execute("insert or replace into files values(?,?,?,?,?,?)", params![one.path, one.size, one.mtime, session.lines, tail(&one.path, one.size), s])?;
    Ok(())
}

/// The name of an answer over all files. A session that was forked repeats the answers before the fork, and they count once.
fn answer(use_: &UsageRow, session: &str, n: usize) -> String {
    match &use_.message_id {
        Some(id) => id.clone(),
        None => format!("{session}/{n}"),
    }
}

/// What a call does, in the words that tell most: the command, the file, or the pattern.
fn what(call: &CallRow) -> String {
    let given = call.tool_input.as_deref().unwrap_or("");
    let text = match serde_json::from_str::<serde_json::Value>(given) {
        Ok(serde_json::Value::Object(input)) => {
            let found = ["command", "cmd", "file_path", "notebook_path", "path", "pattern", "query", "url", "description", "prompt", "code"].iter().find_map(|name| match input.get(*name)? {
                serde_json::Value::String(text) if !text.is_empty() => Some(text.clone()),
                serde_json::Value::Array(words) => Some(words.iter().filter_map(|word| word.as_str()).collect::<Vec<_>>().join(" ")),
                _ => None,
            });
            found.unwrap_or_else(|| if input.is_empty() { String::new() } else { given.to_string() })
        }
        Ok(serde_json::Value::String(text)) => text,
        _ => given.to_string(),
    };
    // Codex wraps a command in a shell of its own.
    let text = text.strip_prefix("bash -lc ").or_else(|| text.strip_prefix("/bin/zsh -lc ")).map(str::to_string).unwrap_or(text);
    // What was written into a file is what one looks for later, so it stands behind the file's name.
    let mut text = text;
    if let Ok(serde_json::Value::Object(input)) = serde_json::from_str(given) {
        for name in ["old_string", "old_str", "new_string", "new_str", "content", "file_text", "new_source", "edits"] {
            input.get(name).into_iter().for_each(|value| strings(value, &mut text));
        }
    }
    cut(&text, 100_000)
}

fn strings(value: &serde_json::Value, out: &mut String) {
    match value {
        serde_json::Value::String(text) => out.extend(["\n", text]),
        serde_json::Value::Array(all) => all.iter().for_each(|one| strings(one, out)),
        serde_json::Value::Object(all) => all.values().for_each(|one| strings(one, out)),
        _ => {}
    }
}

/// A name as it may stand anywhere: in a line of its own and with nothing that steers a terminal.
fn plain(name: &str) -> String {
    name.chars().filter(|c| !c.is_control() && !matches!(*c as u32, 0x200b..=0x200f | 0x2028..=0x202e | 0x2066..=0x2069)).collect()
}

/// Chinese, Japanese and Thai have no spaces between words, so each of their letters is a word of its own in the index.
pub fn wide(c: char) -> bool {
    matches!(c as u32, 0x0e00..=0x0eff | 0x1000..=0x109f | 0x1780..=0x17ff | 0x3040..=0x30ff | 0x3400..=0x4dbf | 0x4e00..=0x9fff | 0xf900..=0xfaff | 0x20000..=0x3ffff)
}

pub fn spread(text: &str) -> std::borrow::Cow<'_, str> {
    if text.is_ascii() || !text.chars().any(wide) {
        return text.into();
    }
    let mut out = String::with_capacity(text.len() * 2);
    for c in text.chars() {
        if wide(c) {
            out.extend([' ', c, ' ']);
        } else {
            out.push(c);
        }
    }
    out.into()
}

/// What a call waits for, or None if it works.
fn wait(call: &CallRow, what: &str) -> Option<&'static str> {
    if call.tool_input.as_deref().is_some_and(|input| input.contains("\"run_in_background\":true")) {
        return None;
    }
    match call.tool_name.as_deref().unwrap_or("") {
        "AskUserQuestion" | "ask_user" | "request_user_input" => return Some("for you"),
        "Agent" | "Task" | "task" => return Some("for a helper"),
        "Poll" | "TaskOutput" | "BashOutput" | "Monitor" | "read_bash" | "read_agent" | "wait" | "wait_agent" => return Some("for a program"),
        "Bash" | "bash" | "command" | "exec_command" | "shell" | "PowerShell" => {}
        _ => return None,
    }
    // What stands in quotes is a text, such as the message of a commit.
    let (mut bare, mut quote) = (String::new(), None);
    for c in what.chars() {
        match quote {
            Some(open) if c == open => quote = None,
            Some(_) => {}
            None if c == '"' || c == '\'' => quote = Some(c),
            None => bare.push(c),
        }
    }
    let words: Vec<&str> = bare.split(|c: char| c.is_whitespace() || ";&|()".contains(c)).filter(|word| !word.is_empty()).collect();
    let sleeps = words.windows(2).any(|two| two[0] == "sleep" && two[1].starts_with(|c: char| c.is_ascii_digit() || c == '$'));
    if sleeps {
        return Some(if words.iter().any(|word| matches!(*word, "while" | "until" | "for")) { "in a loop" } else { "asleep" });
    }
    let has = |a: &str, b: &str| words.windows(2).any(|two| two[0] == a && two[1] == b);
    (has("run", "watch") || has("ph", "wait") || has("tail", "-f") || has("tail", "-F") || words.contains(&"--watch")).then_some("for a program")
}

pub fn cut(text: &str, most: usize) -> String {
    match text.char_indices().nth(most) {
        Some((at, _)) => text[..at].to_string(),
        None => text.to_string(),
    }
}

pub fn line_of(text: &str, most: usize) -> String {
    cut(&text.split_whitespace().take(most).collect::<Vec<_>>().join(" "), most)
}

/// A worktree belongs to the repository that it is of.
fn root_of(folder: &str) -> &str {
    ["/.github/worktrees/", "/.claude/worktrees/", "/.worktrees/", "/.trees/"].iter().filter_map(|mark| folder.find(mark)).min().map_or(folder.trim_end_matches('/'), |at| &folder[..at])
}

fn project_of(root: &str) -> &str {
    root.rsplit('/').next().unwrap_or("")
}

/// Milliseconds since 1970 of a time such as 2026-12-25T10:00:00.123Z or with an offset.
pub fn millis(text: &str) -> Option<i64> {
    let bytes = text.as_bytes();
    let number = |from: usize, to: usize| text.get(from..to)?.parse::<i64>().ok();
    if bytes.len() < 19 || bytes[4] != b'-' {
        return None;
    }
    let (year, month, day) = (number(0, 4)?, number(5, 7)?, number(8, 10)?);
    let mut ms = (days(year, month, day) * 86_400 + number(11, 13)? * 3600 + number(14, 16)? * 60 + number(17, 19)?) * 1000;
    let mut rest = text.get(19..)?;
    if let Some(part) = rest.strip_prefix('.') {
        let digits = part.len() - part.trim_start_matches(|c: char| c.is_ascii_digit()).len();
        ms += format!("{:0<3}", &part[..digits.min(3)]).parse::<i64>().unwrap_or(0);
        rest = &part[digits..];
    }
    if rest.len() >= 6 && (rest.starts_with('+') || rest.starts_with('-')) {
        let away = rest.get(1..3)?.parse::<i64>().ok()? * 60 + rest.get(4..6)?.parse::<i64>().ok()?;
        ms -= if rest.starts_with('+') { away } else { -away } * 60_000;
    }
    Some(ms)
}

/// Days since 1970 of a date (Howard Hinnant's algorithm).
pub fn days(year: i64, month: i64, day: i64) -> i64 {
    let year = if month <= 2 { year - 1 } else { year };
    let era = year.div_euclid(400);
    let of_era = year - era * 400;
    let of_year = (153 * (month + if month > 2 { -3 } else { 9 }) + 2) / 5 + day - 1;
    era * 146_097 + of_era * 365 + of_era / 4 - of_era / 100 + of_year - 719_468
}

/// The local time of a moment, so that a day is his day.
pub fn local(ms: i64) -> libc::tm {
    let mut out: libc::tm = unsafe { std::mem::zeroed() };
    let seconds = (ms / 1000) as libc::time_t;
    unsafe { libc::localtime_r(&seconds, &mut out) };
    out
}

/// The local day since 1970, and the hour.
pub fn day_hour(ms: i64) -> (i64, i64) {
    let at = local(ms);
    (days(at.tm_year as i64 + 1900, at.tm_mon as i64 + 1, at.tm_mday as i64), at.tm_hour as i64)
}

/// When a local day begins, in milliseconds.
pub fn midnight(day: i64) -> i64 {
    let away = |ms: i64| local(ms).tm_gmtoff * 1000;
    let guess = day * 86_400_000 - away(day * 86_400_000);
    day * 86_400_000 - away(guess)
}
