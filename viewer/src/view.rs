//! The screens: the list with search, a session to read, insights, usage and help.
use crate::ask::{self, Call, Facts, Hit, Item, Meta, Wish};
use crate::cells::*;
use crate::index::{self, Homes, Index, Progress};
use crate::ph::{Pane, Ph};
use rusqlite::Connection;
use std::collections::{HashMap, HashSet};
use std::path::PathBuf;
use std::sync::atomic::{AtomicU64, Ordering};
use std::sync::mpsc::{Receiver, Sender, channel};
use std::sync::{Arc, RwLock};
use std::time::{Duration, Instant, SystemTime, UNIX_EPOCH};

pub struct Setup {
    pub index: PathBuf,
    pub stars: PathBuf,
    pub homes: Homes,
    pub threads: usize,
    pub ph: Option<Ph>,
    pub words: String,
}

#[derive(Clone, Copy, PartialEq)]
enum Screen {
    List,
    Read,
    Insights,
    Usage,
    Help,
}

/// What the threads beside the drawing tell.
enum News {
    Sessions(Vec<Meta>),
    Reading(Option<Progress>),
    Hits { turn: u64, hits: HashMap<i64, Hit>, all: bool, took: Duration },
    Passage { id: i64, text: String },
    Facts { turn: u64, facts: Box<Facts> },
    Live(HashMap<String, Pane>),
    Note(String),
}

enum Job {
    Find { turn: u64, wish: Wish },
    Passage { id: i64, words: Vec<String> },
    Facts { turn: u64, wish: Wish, days: Option<i64>, stars: HashSet<String>, live: HashSet<String> },
}

struct Open {
    s: i64,
    items: Vec<Item>,
    /// Which items show all of what they have. Calls that follow each other are one block, named after the first.
    open: HashSet<i64>,
    shut: HashSet<i64>,
    printed: HashMap<i64, String>,
    lines: Vec<Line>,
    laid: usize,
    pick: usize,
    top: usize,
    find: Option<String>,
    found: String,
    lines_known: i64,
    /// When the session was last seen to have changed.
    seen: (i64, i64),
}

#[derive(Clone)]
struct Line {
    row: Row,
    /// The item it belongs to, by its place in items, and whether it is the first line of it.
    item: usize,
    head: bool,
    /// The head of a block of calls, not a call.
    block: bool,
}

#[derive(Clone, Copy)]
enum Spot {
    Screen(Screen),
    Session(usize),
    Line(usize),
    Range(usize),
}

const RANGES: [(&str, Option<i64>); 4] = [("7 days", Some(7)), ("30 days", Some(30)), ("90 days", Some(90)), ("all", None)];
const AGENTS: [(&str, &str, Colour); 3] = [("claude", "◆", PINK), ("codex", "▣", BLUE), ("copilot", "»", PURPLE)];

fn mark(agent: &str) -> (&'static str, Colour) {
    let (_, mark, colour) = AGENTS[ask::lane(agent)];
    (mark, colour)
}

fn state(state: &str) -> (&'static str, &'static str, Colour) {
    match state {
        "blocked" => ("●", "waits for you", AMBER),
        "working" => ("◐", "works", BLUE),
        "done" => ("✓", "done, not seen", GREEN),
        "error" => ("✕", "ended with an error", RED),
        _ => ("○", "idle", DIM),
    }
}

pub fn now() -> i64 {
    SystemTime::now().duration_since(UNIX_EPOCH).map_or(0, |now| now.as_millis() as i64)
}

pub fn many(n: i64) -> String {
    match n {
        0..=9_999 => {
            let text = n.to_string();
            if text.len() > 3 { format!("{},{}", &text[..text.len() - 3], &text[text.len() - 3..]) } else { text }
        }
        10_000..=999_499 => format!("{:.0}k", n as f64 / 1e3),
        999_500..=999_949_999 => format!("{:.1}M", n as f64 / 1e6),
        _ => format!("{:.1}B", n as f64 / 1e9),
    }
}

pub fn dollars(cost: f64) -> String {
    match cost {
        c if c >= 10_000.0 => format!("${:.1}k", c / 1e3),
        c if c >= 100.0 => format!("${}", many(c.round() as i64)),
        c => format!("${c:.2}"),
    }
}

pub fn span(ms: i64) -> String {
    match ms {
        ..1_000 => format!("{ms}ms"),
        1_000..60_000 => format!("{}s", ms / 1000),
        60_000..5_400_000 => format!("{}m", ms / 60_000),
        5_400_000..172_800_000 => format!("{:.1}h", ms as f64 / 3.6e6),
        _ => format!("{:.0}h", ms as f64 / 3.6e6),
    }
}

fn ago(at: i64, now: i64) -> String {
    match (now - at) / 1000 {
        ..60 => "now".into(),
        s @ 60..3600 => format!("{}m", s / 60),
        s @ 3600..86_400 => format!("{}h", s / 3600),
        s @ 86_400..31_536_000 => format!("{}d", s / 86_400),
        s => format!("{}y", s / 31_536_000),
    }
}

const MONTHS: [&str; 12] = ["Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"];
const WEEK: [&str; 7] = ["Mon", "Tue", "Wed", "Thu", "Fri", "Sat", "Sun"];

pub fn date(at: i64) -> String {
    let t = index::local(at);
    format!("{} {} {:02}:{:02}", t.tm_mday, MONTHS[t.tm_mon as usize % 12], t.tm_hour, t.tm_min)
}

/// Day and month of a day since 1970.
fn day(day: i64) -> (i64, i64) {
    let z = day + 719_468;
    let of_era = z.rem_euclid(146_097);
    let year = (of_era - of_era / 1460 + of_era / 36_524 - of_era / 146_096) / 365;
    let of_year = of_era - (365 * year + year / 4 - year / 100);
    let m = (5 * of_year + 2) / 153;
    (of_year - (153 * m + 2) / 5 + 1, if m < 10 { m + 3 } else { m - 9 })
}

/// One thing or many.
pub fn counted(n: i64, name: &str) -> String {
    format!("{} {name}{}", many(n), if n == 1 { "" } else { "s" })
}

/// How to go on with a session without ph. None if its id is not one that an agent gives: he may paste this into a shell.
pub fn resume(meta: &Meta) -> Option<String> {
    let id = usable(&meta.key)?;
    let command = match meta.agent.as_str() {
        "codex" => format!("codex resume {id}"),
        "copilot" => format!("copilot --resume {id}"),
        _ => format!("claude --resume {id}"),
    };
    Some(format!("cd '{}' && {command}", meta.folder.replace('\'', "'\\''")))
}

fn usable(id: &str) -> Option<&str> {
    (id.starts_with(|c: char| c.is_ascii_alphanumeric()) && id.chars().all(|c| c.is_ascii_alphanumeric() || "-_.".contains(c))).then_some(id)
}

struct View {
    all: Arc<RwLock<Vec<Meta>>>,
    place: HashMap<i64, usize>,
    helpers: HashMap<String, Vec<usize>>,
    rows: Vec<usize>,
    db: Connection,
    jobs: Sender<Job>,
    turn: Arc<AtomicU64>,
    facts_turn: u64,
    ph: Option<Ph>,
    stars_at: PathBuf,
    stars: HashSet<String>,
    screen: Screen,
    back: Screen,
    wish_text: String,
    wish: Wish,
    lit: Vec<String>,
    hits: HashMap<i64, Hit>,
    whole: bool,
    took: Option<Duration>,
    /// Until a key or a click comes, the first row stays picked, also when another session comes there.
    touched: bool,
    /// Enter came while the search had nothing to open yet.
    asked: bool,
    pick: usize,
    top: usize,
    every: bool,
    unfolded: HashSet<i64>,
    /// How many sessions the list has, without the helpers that the arrow shows.
    found: usize,
    passage: (i64, String),
    last: (i64, Vec<(bool, String)>),
    live: HashMap<String, Pane>,
    reading: Option<Progress>,
    loaded: bool,
    open: Option<Open>,
    facts: Option<Box<Facts>>,
    range: usize,
    down: usize,
    note: String,
    size: (usize, usize),
    spots: Vec<(usize, usize, usize, Spot)>,
}

pub fn run(setup: Setup) -> Result<(), String> {
    let problem = |error| index::trouble(&setup.index, error);
    // Made here, so that every other connection finds its tables.
    let index = Index::new(&setup.index, setup.homes).map_err(problem)?;
    let db = ask::reader(&setup.index).map_err(problem)?;
    let mut terminal = Terminal::open().map_err(|error| error.to_string())?;
    let (tell, news) = channel::<News>();
    let (jobs, work) = channel::<Job>();
    let all: Arc<RwLock<Vec<Meta>>> = Arc::default();
    let turn = Arc::new(AtomicU64::new(0));
    let wake = terminal.waker();
    let send = move |tell: &Sender<News>, news: News| {
        let _ = tell.send(news);
        wake();
    };
    spawn("reader", { let (tell, send, path, threads) = (tell.clone(), send.clone(), setup.index.clone(), setup.threads); move || keep_reading(index, &path, threads, &|news| send(&tell, news)) });
    spawn("finder", { let (tell, send, path, all, turn) = (tell.clone(), send.clone(), setup.index.clone(), all.clone(), turn.clone()); move || answer(&path, work, &all, &turn, &|news| send(&tell, news)) });
    if let Some(ph) = setup.ph.clone() {
        spawn("ph", { let (tell, send) = (tell.clone(), send.clone()); move || {
            let mut last = None;
            loop {
                match ph.live() {
                    Ok(live) if last.as_ref() != Some(&live) => { last = Some(live.clone()); send(&tell, News::Live(live)) }
                    Ok(_) => {}
                    Err(error) => return send(&tell, News::Note(format!("ph does not answer: {error}"))),
                }
                std::thread::sleep(Duration::from_secs(2));
            }
        }});
    }
    let mut view = View {
        all, place: HashMap::new(), helpers: HashMap::new(), rows: Vec::new(), db, jobs, turn, facts_turn: 0, ph: setup.ph, stars: ask::stars(&setup.stars), stars_at: setup.stars, screen: Screen::List, back: Screen::List,
        wish_text: String::new(), wish: Wish::default(), lit: Vec::new(), hits: HashMap::new(), whole: true, took: None, touched: false, asked: false, pick: 0, top: 0, every: false, unfolded: HashSet::new(), found: 0, passage: (0, String::new()), last: (0, Vec::new()),
        live: HashMap::new(), reading: None, loaded: false, open: None, facts: None, range: 1, down: 0, note: String::new(), size: terminal.size(), spots: Vec::new(),
    };
    view.typed(setup.words);
    loop {
        view.size = terminal.size();
        let rows = view.draw();
        terminal.draw(&rows);
        let keys = terminal.keys(10_000);
        for key in keys {
            if key == Key::Closed || !view.key(key) {
                return Ok(());
            }
        }
        while let Ok(news) = news.try_recv() {
            view.hear(news);
        }
    }
}

fn spawn(name: &str, work: impl FnOnce() + Send + 'static) {
    let _ = std::thread::Builder::new().name(name.into()).spawn(work);
}

/// Keeps the index up to date. Of several viewers one does it, and the others see what it wrote.
fn keep_reading(mut index: Index, path: &std::path::Path, threads: usize, tell: &dyn Fn(News)) {
    let lock = std::fs::OpenOptions::new().create(true).truncate(false).write(true).open(path.with_extension("lock")).ok();
    let mut mine = false;
    let (mut seen, mut last) = (-1, Instant::now());
    loop {
        if !mine {
            use std::os::fd::AsRawFd;
            mine = lock.as_ref().is_none_or(|file| unsafe { libc::flock(file.as_raw_fd(), libc::LOCK_EX | libc::LOCK_NB) } == 0);
        }
        let begun = Instant::now();
        let mut read = 0;
        if mine {
            let shown = ask::reader(path);
            let done = index.refresh(threads, &mut |progress| {
                // While much is read the list grows, but not at each step.
                if progress.all > 20 {
                    tell(News::Reading(Some(progress)));
                    if last.elapsed() > Duration::from_secs(2) {
                        if let Some(all) = shown.as_ref().ok().and_then(|db| ask::sessions(db).ok()) {
                            tell(News::Sessions(all));
                        }
                        last = Instant::now();
                    }
                }
                true
            });
            match done {
                Ok(n) => read = n,
                Err(error) => tell(News::Note(format!("the index can't be written: {error}"))),
            }
            tell(News::Reading(None));
        }
        let version = ask::version(&index.db);
        if read > 0 || version != seen {
            match ask::sessions(&index.db) {
                Ok(all) => tell(News::Sessions(all)),
                Err(error) => tell(News::Note(format!("the index can't be read: {error}"))),
            }
        }
        seen = version;
        // A long session that grows all the time is read again whole each time, so what that takes sets the pace.
        std::thread::sleep((begun.elapsed() * 10).clamp(Duration::from_secs(2), Duration::from_secs(30)));
    }
}

/// Answers what the screens ask, the newest question first. What nobody waits for any more is dropped.
fn answer(path: &std::path::Path, work: Receiver<Job>, all: &RwLock<Vec<Meta>>, turn: &AtomicU64, tell: &dyn Fn(News)) {
    let Ok(db) = ask::reader(path) else { return };
    while let Ok(job) = work.recv() {
        let done: rusqlite::Result<()> = match job {
            Job::Find { turn: mine, wish } => {
                let stop = || turn.load(Ordering::Relaxed) != mine;
                let Some((query, _)) = wish.query().filter(|_| !stop()) else { continue };
                let (began, at) = (Instant::now(), now());
                let chosen: Option<HashSet<i64>> = (wish.project.is_some() || wish.agent.is_some() || wish.days.is_some() || !wish.is.is_empty()).then(|| all.read().unwrap().iter().filter(|meta| wish.takes(meta, at)).map(|meta| meta.s).collect());
                let takes = |s: i64| chosen.as_ref().is_none_or(|chosen| chosen.contains(&s));
                // A first look that is quick, then a long one.
                let run = |most| -> rusqlite::Result<bool> {
                    let (hits, whole) = ask::find(&db, &query, &takes, most, &stop)?;
                    if !stop() {
                        tell(News::Hits { turn: mine, hits, all: whole, took: began.elapsed() });
                    }
                    Ok(whole)
                };
                run(300).and_then(|whole| if whole || stop() { Ok(true) } else { run(20_000) }).map(|_| ())
            }
            Job::Passage { id, words } => {
                let text = match ask::item(&db, id) {
                    Some(Item::Said { text, .. }) => text,
                    Some(Item::Call(call)) => {
                        let s = db.query_row("select s from calls where id=?", [id], |row| row.get::<_, i64>(0)).unwrap_or(0);
                        let printed = all.read().unwrap().iter().find(|meta| meta.s == s).map(|meta| ask::output(meta, &call).unwrap_or_default()).unwrap_or_default();
                        // What was run stands first, unless only what it printed has the words.
                        if places(&call.what, &words).is_empty() { printed } else { format!("{}\n{printed}", call.what) }
                    }
                    None => String::new(),
                };
                let from = text[..best(&text, &words)].char_indices().rev().nth(200).map_or(0, |(at, _)| at);
                tell(News::Passage { id, text: index::cut(&text[from..], 3000) });
                Ok(())
            }
            Job::Facts { turn: mine, wish, days, stars, live } => {
                let today = index::day_hour(now()).0;
                let metas = all.read().unwrap().clone();
                let since = days.map_or(0, |days| today - days + 1);
                ask::facts(&db, &metas, &|meta| Wish { days: None, ..wish.clone() }.takes(meta, 0) && wish.marked(meta, stars.contains(&meta.key), live.contains(&meta.key)), since).map(|facts| tell(News::Facts { turn: mine, facts: Box::new(facts) }))
            }
        };
        if let Err(error) = done {
            tell(News::Note(format!("the index can't answer: {error}")));
        }
    }
}

impl View {
    fn hear(&mut self, news: News) {
        match news {
            News::Sessions(all) => {
                let picked = self.picked().map(|meta| meta.s);
                self.place = all.iter().enumerate().map(|(at, meta)| (meta.s, at)).collect();
                self.helpers.clear();
                for (at, meta) in all.iter().enumerate() {
                    if let Some(parent) = &meta.parent {
                        self.helpers.entry(parent.clone()).or_default().push(at);
                    }
                }
                *self.all.write().unwrap() = all;
                self.loaded = true;
                self.last.0 = 0;
                self.choose(picked);
                if self.wish.query().is_some() {
                    self.search();
                }
                if matches!(self.screen, Screen::Insights | Screen::Usage) && self.reading.is_none() {
                    self.ask_facts();
                }
                self.grow();
            }
            News::Reading(progress) => self.reading = progress,
            News::Hits { turn, hits, all, took } if turn == self.turn.load(Ordering::Relaxed) => {
                let picked = if self.hits.is_empty() { None } else { self.picked().map(|meta| meta.s) };
                (self.hits, self.whole, self.took) = (hits, all, Some(took));
                self.choose(picked.filter(|_| self.pick > 0));
                if self.asked && self.screen == Screen::List && !self.rows.is_empty() {
                    self.asked = false;
                    self.enter();
                } else if all && self.reading.is_none() {
                    self.asked = false; // Nothing was found, so a session that comes later opens only by a new Enter.
                }
            }
            News::Passage { id, text } => self.passage = (id, text),
            News::Facts { turn, facts } if turn == self.facts_turn => self.facts = Some(facts),
            News::Live(live) => {
                self.live = live;
                let picked = self.picked().map(|meta| meta.s);
                self.choose(picked);
            }
            News::Note(note) => self.note = one_line(&note),
            _ => {}
        }
    }

    fn meta(&self, at: usize) -> Option<Meta> {
        self.all.read().unwrap().get(at).cloned()
    }

    fn by_id(&self, s: i64) -> Option<Meta> {
        self.place.get(&s).and_then(|at| self.meta(*at))
    }

    fn picked(&self) -> Option<Meta> {
        self.rows.get(self.pick).and_then(|at| self.meta(*at))
    }

    fn pane(&self, meta: &Meta) -> Option<&Pane> {
        if meta.helper { None } else { self.live.get(&meta.key) }
    }

    /// The sessions that the list shows, in order. The one with this id stays picked if it is still there.
    fn choose(&mut self, picked: Option<i64>) {
        let all = self.all.read().unwrap();
        let (searching, at) = (self.wish.query().is_some() || self.wish.signs(), now());
        let every = self.every || self.wish.has("all");
        let title = self.wish.words.trim().to_lowercase();
        let mut rows: Vec<(i64, i64, usize)> = Vec::new();
        for (n, meta) in all.iter().enumerate() {
            if !self.wish.takes(meta, at) {
                continue;
            }
            let found = searching.then(|| self.hits.contains_key(&meta.s) || !title.is_empty() && meta.title.to_lowercase().contains(&title));
            let shown = self.wish.lists(meta, found.or(every.then_some(true)), self.stars.contains(&meta.key), self.pane(meta).is_some());
            if shown {
                let waits = !searching && self.pane(meta).is_some_and(|pane| pane.state == "blocked");
                rows.push((if waits { 0 } else { 1 }, -meta.end, n));
            }
        }
        rows.sort_unstable();
        let there: HashSet<usize> = rows.iter().map(|row| row.2).collect();
        let mut list = Vec::with_capacity(rows.len());
        for (_, _, n) in rows {
            list.push(n);
            if self.unfolded.contains(&all[n].s) && !every {
                list.extend(self.helpers.get(&all[n].key).into_iter().flatten().copied().filter(|at| !there.contains(at)));
            }
        }
        self.pick = picked.filter(|_| self.touched).and_then(|s| list.iter().position(|at| all[*at].s == s)).unwrap_or(self.pick.min(list.len().saturating_sub(1)));
        self.found = there.len();
        self.rows = list;
    }

    fn typed(&mut self, text: String) {
        self.wish_text = text;
        self.wish = Wish::read(&self.wish_text);
        self.lit = self.wish.query().map(|(_, lit)| lit).unwrap_or_default();
        self.pick = 0;
        self.touched = false;
        self.top = 0;
        self.took = None;
        if self.lit.is_empty() {
            self.turn.fetch_add(1, Ordering::Relaxed);
            self.hits.clear();
        } else {
            self.search();
        }
        self.choose(None);
        if matches!(self.screen, Screen::Insights | Screen::Usage) {
            self.ask_facts();
        }
        if let Some(odd) = self.wish.odd() {
            self.note = format!("is:{odd} is no filter, F1 lists them");
        }
    }

    /// The days that the numbers are about: those in the box, or those of the row above them.
    fn days(&self) -> Option<i64> {
        self.wish.days.map(|days| (days.ceil() as i64).max(1)).or(RANGES[self.range].1)
    }

    fn search(&mut self) {
        let turn = self.turn.fetch_add(1, Ordering::Relaxed) + 1;
        let _ = self.jobs.send(Job::Find { turn, wish: self.wish.clone() });
    }

    fn ask_facts(&mut self) {
        self.facts_turn += 1;
        let _ = self.jobs.send(Job::Facts { turn: self.facts_turn, wish: Wish { words: String::new(), ..self.wish.clone() }, days: self.days(), stars: self.stars.clone(), live: self.live.keys().cloned().collect() });
        if !self.wish.words.trim().is_empty() {
            self.note = "words do not count here, only filters".into();
        }
    }

    // Drawing

    fn draw(&mut self) -> Vec<Row> {
        let (w, h) = self.size;
        self.spots.clear();
        let mut out = vec![self.head(w), Row::default().add("━".repeat(w), NEON)];
        let room = h.saturating_sub(3);
        let body = match self.screen {
            Screen::List => self.list(w, room),
            Screen::Read => self.read(w, room),
            Screen::Insights => self.scrolled(|view, w| view.insights(w), w, room),
            Screen::Usage => self.scrolled(|view, w| view.usage(w), w, room),
            Screen::Help => self.scrolled(|_, w| help(w), w, room),
        };
        out.extend(body.into_iter().take(room));
        out.resize(h.saturating_sub(1).max(2), Row::default());
        let keys = match self.screen {
            Screen::List => "esc clear, end   F1 help   type to search   ↑↓ choose   ⏎ read   ⇥ insights   → helpers   ^S star   ^O go there   ^R all runs",
            Screen::Read if self.open.as_ref().is_some_and(|open| open.find.is_some()) => "type what to find in this session   ⏎ next   esc done",
            Screen::Read => "esc back   ↑↓ move   ⏎ open, close   n p your messages   f F failures   / find   ^O go there   ^S star   ? help",
            Screen::Help => "esc back",
            _ => "esc back   ← → time   ↑↓ move   filters such as p: a: count here too   ⇥ next screen",
        };
        out.push(Row::default().add(" ", DIM).add(keys, DIM));
        if self.is_long(&self.note) {
            // Whole and over the full width, so that a command can be copied.
            let lines = wrap(&self.note, w);
            let from = out.len().saturating_sub(lines.len() + 1).max(2);
            out.truncate(from);
            out.push(Row::default().add("─".repeat(w), NEON));
            out.extend(lines.into_iter().map(|line| Row::default().add(line, WHITE)));
        }
        out.truncate(h);
        out
    }

    /// Too long for the corner at the top.
    fn is_long(&self, note: &str) -> bool {
        note.contains('\n') || width(note) > self.size.0 / 2
    }

    fn head(&mut self, w: usize) -> Row {
        let mut row = Row::default().bold(" φ ", NEON);
        for (name, screen) in [("sessions", Screen::List), ("insights", Screen::Insights), ("usage", Screen::Usage)] {
            let on = self.screen == screen || screen == Screen::List && self.screen == Screen::Read;
            self.spots.push((0, row.width, row.width + name.len() + 2, Spot::Screen(screen)));
            row = if on { row.join(&Row::on(Some(PICK)).bold(format!(" {name} "), WHITE)) } else { row.add(format!(" {name} "), DIM) };
        }
        let right = if !self.note.is_empty() && !self.is_long(&self.note) {
            self.note.clone()
        } else if let Some(progress) = self.reading {
            format!("reading {} of {} files", many(progress.done as i64), many(progress.all as i64))
        } else if !self.loaded {
            "looking for sessions ...".into()
        } else if self.wish.query().is_some() {
            match self.took {
                Some(took) => format!("{}, {:.0} ms", if self.whole { counted(self.found as i64, "session") } else { format!("{}+ sessions", many(self.found as i64)) }, took.as_secs_f64() * 1e3),
                None => "...".into(),
            }
        } else {
            counted(self.found as i64, "session")
        };
        let finding = self.open.as_ref().filter(|_| self.screen == Screen::Read).and_then(|open| open.find.clone());
        let (sign, text) = match &finding { Some(text) => (" / ", text), None => (" ❯ ", &self.wish_text) };
        let right = fit(&right, width(&right).min(w / 2));
        let room = w.saturating_sub(row.width + 5 + width(&right));
        row = row.add(sign, NEON);
        let text = clean(text).replace('\n', " ");
        if text.is_empty() {
            row = row.add("▏", NEON).fit("search all that was said, run and printed", FAINT, room.saturating_sub(1));
        } else {
            // The end is what he types.
            let mut skip = text.chars();
            while width(skip.as_str()) + 1 > room && skip.next().is_some() {}
            row = row.add(skip.as_str().to_string(), WHITE).add("▏", NEON);
        }
        let at = w.saturating_sub(width(&right) + 1);
        row.to(at).add(right, DIM)
    }

    fn list(&mut self, w: usize, h: usize) -> Vec<Row> {
        let wide = w >= 100;
        // From 70 columns on the list has room for its numbers.
        let left = if wide { (w * 3 / 5).max(70) } else { w };
        let side = if wide { self.beside(w - left - 2, h) } else { Vec::new() };
        self.top = self.top.min(self.rows.len().saturating_sub(h)).min(self.pick);
        if self.pick >= self.top + h {
            self.top = self.pick + 1 - h;
        }
        let at = now();
        let all = self.all.clone();
        let all = all.read().unwrap();
        let mut out = Vec::new();
        for y in 0..h {
            let n = self.top + y;
            let on = n == self.pick;
            let mut row = Row::on(on.then_some(PICK));
            if let Some(meta) = self.rows.get(n).and_then(|at| all.get(*at)) {
                self.spots.push((y + 2, 0, left, Spot::Session(n)));
                let (sign, colour) = mark(&meta.agent);
                row = row.add(if on { "▎" } else { " " }, NEON);
                row = match self.pane(meta) {
                    Some(pane) => { let (sign, _, colour) = state(&pane.state); row.add(sign, colour) }
                    None if self.stars.contains(&meta.key) => row.add("★", AMBER),
                    None => row.add(" ", DIM),
                };
                let kids = self.helpers.get(&meta.key).map_or(0, Vec::len);
                row = row.add(" ", DIM).add(sign, colour).add(if meta.helper { "  ↳ " } else if self.unfolded.contains(&meta.s) && kids > 0 { " ▾ " } else if !meta.attended { " · " } else { "   " }, DIM);
                let tail = if left >= 70 { 36 } else { 17 };
                let title = one_line(&meta.title);
                let room = left.saturating_sub(row.width + tail);
                row = row.lit(if title.is_empty() { "(nothing said)" } else { &title }, &self.lit, if on { WHITE } else if meta.helper || !meta.attended { SOFT } else { TEXT }, room, false);
                if left >= 70 {
                    row = row.add(" ", DIM).fit(&one_line(&meta.project), SOFT, 14);
                    row = match self.hits.get(&meta.s).filter(|_| !self.lit.is_empty()) {
                        Some(hit) => row.right(&format!("{}×", many(hit.count as i64)), PURPLE, 6),
                        None => row.right(&many(meta.calls), DIM, 6),
                    };
                    row = row.right(&if meta.failed > 0 { many(meta.failed) } else { String::new() }, if meta.failed > 9 { RED } else { mix(DIM, RED, 0.5) }, 6);
                    row = row.right(&ago(meta.end, at), DIM, 6);
                } else {
                    row = row.add(" ", DIM).fit(&one_line(&meta.project), SOFT, 10).right(&ago(meta.end, at), DIM, 5);
                }
                row = row.to(left);
            }
            if wide {
                row.ground = None;
                row = row.to(left).add("│ ", FAINT);
                if let Some(side) = side.get(y) {
                    row = row.join(side);
                }
            }
            out.push(row);
        }
        let nothing = self.rows.is_empty() && self.loaded && self.reading.is_none() && (self.took.is_some() || self.lit.is_empty());
        if nothing && let Some(first) = out.first_mut() {
            *first = Row::default().add("   nothing found", DIM);
        }
        out
    }

    /// The facts of the session that is picked, and the place that was found or the last words.
    fn beside(&mut self, w: usize, h: usize) -> Vec<Row> {
        let Some(meta) = self.picked() else { return Vec::new() };
        let mut out: Vec<Row> = wrap(&one_line(&meta.title), w).into_iter().take(3).map(|line| Row::default().bold(line, WHITE)).collect();
        out.push(Row::default());
        if let Some(pane) = self.pane(&meta) {
            let (sign, says, colour) = state(&pane.state);
            out.push(Row::default().bold(format!("{sign} {says}"), colour).add(format!("  in pane {}", pane.pane), DIM));
            out.extend(wrap(&one_line(&pane.message), w).into_iter().filter(|line| !line.is_empty()).take(3).map(|line| Row::default().add(line, if pane.state == "blocked" { AMBER } else { SOFT })));
            out.push(Row::default());
        }
        let fact = |name: &str, value: String, colour| Row::default().fit(name, DIM, 11).add(value, colour);
        out.push(fact("project", format!("{}{}", one_line(&meta.project), if meta.branch.is_empty() { String::new() } else { format!("  on {}", one_line(&meta.branch)) }), TEXT));
        out.push(fact("agent", format!("{}{}", meta.agent, if meta.model.is_empty() { String::new() } else { format!(", {}", one_line(&meta.model)) }), mark(&meta.agent).1));
        out.push(fact("when", format!("{}, for {}", date(meta.start), span(meta.end - meta.start)), TEXT));
        out.push(fact("you wrote", if meta.helper { "nothing, an agent started it".into() } else if !meta.attended { "nothing, a program ran it".into() } else { counted(meta.spoken, "message") }, TEXT));
        out.push(fact("calls", many(meta.calls), TEXT));
        if meta.failed > 0 {
            out.push(fact("failed", format!("{}  {}%", many(meta.failed), 100 * meta.failed / meta.calls.max(1)), RED));
        }
        if meta.refused > 0 {
            out.push(fact("refused", many(meta.refused), AMBER));
        }
        if meta.waited > 0 {
            out.push(fact("waited", span(meta.waited), AMBER));
        }
        out.push(fact("tokens", format!("{} in, {} out{}", many(meta.tokens[0] + meta.tokens[2] + meta.tokens[3]), many(meta.tokens[1]), meta.cost.map_or(String::new(), |cost| format!(", {}", dollars(cost)))), TEXT));
        if let Some(helpers) = self.helpers.get(&meta.key).filter(|_| !meta.helper) {
            out.push(fact("helpers", many(helpers.len() as i64), TEXT));
        }
        out.push(Row::default());
        if let Some(hit) = self.hits.get(&meta.s).copied().filter(|_| !self.lit.is_empty()) {
            if self.passage.0 != hit.id {
                self.passage = (hit.id, String::new());
                let _ = self.jobs.send(Job::Passage { id: hit.id, words: self.lit.clone() });
            }
            out.push(Row::default().add(format!("found in {}, the last here:", counted(hit.count as i64, "place")), DIM));
            out.extend(wrap(self.passage.1.trim(), w).into_iter().take(h).map(|line| Row::default().lit(&line, &self.lit, SOFT, w, false)));
        } else {
            if self.last.0 != meta.s {
                let ask = || -> rusqlite::Result<Vec<(bool, String)>> {
                    let mut ask = self.db.prepare_cached("select who, substr(text, 1, 1500) from said where s=? and who in (0, 1) order by id desc limit 4")?;
                    ask.query_map([meta.s], |row| Ok((row.get::<_, i64>(0)? == 0, row.get(1)?)))?.collect()
                };
                self.last = (meta.s, ask().unwrap_or_default());
            }
            for (you, text) in self.last.1.iter().rev() {
                out.push(Row::default().add(if *you { "you" } else { "the agent" }, if *you { PINK } else { BLUE }));
                out.extend(wrap(text.trim(), w).into_iter().filter(|line| !line.is_empty()).take(5).map(|line| Row::default().add(line, SOFT)));
                out.push(Row::default());
            }
        }
        out.truncate(h);
        out
    }

    // Reading a session

    fn enter(&mut self) {
        let Some(meta) = self.picked() else { return };
        let items = match ask::items(&self.db, meta.s) {
            Ok(items) => items,
            Err(error) => return self.note = format!("this session can't be read: {error}"),
        };
        self.open = Some(Open { s: meta.s, seen: (meta.end, meta.calls), lines_known: last_line(&items), items, open: HashSet::new(), shut: HashSet::new(), printed: HashMap::new(), lines: Vec::new(), laid: 0, pick: 0, top: 0, find: None, found: String::new() });
        self.screen = Screen::Read;
        if let Some(hit) = self.hits.get(&meta.s).copied().filter(|_| !self.lit.is_empty()) {
            self.jump_to(hit.id);
        }
    }

    /// What has come to the open session since.
    fn grow(&mut self) {
        let Some(meta) = self.open.as_ref().and_then(|open| self.by_id(open.s)) else { return };
        let Some(open) = &mut self.open else { return };
        if open.seen == (meta.end, meta.calls) {
            return;
        }
        open.seen = (meta.end, meta.calls);
        if let Ok(items) = ask::items(&self.db, open.s)
            && (items.len() != open.items.len() || last_line(&items) != open.lines_known)
        {
            let here = open.lines.get(open.pick).map(|line| (line.item, open.pick));
            let at_end = open.pick + 1 >= open.lines.len();
            let first = here.and_then(|(item, pick)| open.lines.iter().position(|line| line.item == item).map(|from| (id_of(&open.items[item]), pick - from)));
            open.lines_known = last_line(&items);
            open.items = items;
            open.laid = 0;
            self.lay();
            let Some(open) = &mut self.open else { return };
            if at_end {
                open.pick = open.lines.len().saturating_sub(1);
            } else if let Some((id, off)) = first {
                open.pick = open.lines.iter().position(|line| id_of(&open.items[line.item]) == id).unwrap_or(0) + off;
            }
        }
    }

    /// All lines of the open session at this width.
    fn lay(&mut self) {
        let w = self.size.0;
        let Some(meta) = self.open.as_ref().and_then(|open| self.by_id(open.s)) else { return };
        let Some(open) = &mut self.open else { return };
        if open.laid == w {
            return;
        }
        open.laid = w;
        let inner = w.saturating_sub(6).clamp(20, 140);
        let lit: Vec<String> = match &open.find {
            Some(text) if !text.is_empty() => vec![text.to_lowercase()],
            _ if !open.found.is_empty() => vec![open.found.to_lowercase()],
            _ => self.lit.clone(),
        };
        let mut lines: Vec<Line> = Vec::new();
        let mut at = 0;
        while at < open.items.len() {
            let mut put = |row: Row, item: usize, head: bool, block: bool| lines.push(Line { row, item, head, block });
            match &open.items[at] {
                Item::Said { id, who, at: when, text, .. } => {
                    let (name, colour, ground) = match who { 0 => ("you", PINK, Some(OWN)), 1 => ("the agent", BLUE, None), 2 => ("a thought", DIM, None), _ => ("a program", DIM, None) };
                    let text = wrap(text.trim(), inner - 2);
                    let most = match who { 0 => 40, 1 => 24, _ => 2 };
                    // One line more than the limit is shown rather than announced.
                    let short = text.len() > most + 1 && !open.open.contains(id);
                    let start = || Row::on(ground).add(if ground.is_some() { "▌" } else { " " }, colour);
                    put(start().bold(name, colour).add(format!("  {}", date(*when)), DIM).to(inner), at, true, false);
                    for line in text.iter().take(if short { most } else { usize::MAX }) {
                        put(start().lit(line, &lit, if *who == 0 { WHITE } else if *who == 1 { TEXT } else { DIM }, inner - 1, false), at, false, false);
                    }
                    if short {
                        put(start().add(format!("▸ {} more lines", text.len() - most), DIM).to(inner), at, false, false);
                    }
                    put(Row::default(), at, false, false);
                    at += 1;
                }
                Item::Call(first) => {
                    let end = (at..open.items.len()).find(|n| !matches!(open.items[*n], Item::Call(_))).unwrap_or(open.items.len());
                    let calls: Vec<&Call> = open.items[at..end].iter().filter_map(|item| if let Item::Call(call) = item { Some(call) } else { None }).collect();
                    let shown = if calls.len() <= 3 { !open.shut.contains(&first.id) } else { open.open.contains(&-first.id) };
                    let mut tools: Vec<(&str, usize)> = Vec::new();
                    for call in &calls {
                        match tools.iter_mut().find(|(tool, _)| *tool == call.tool) { Some(one) => one.1 += 1, None => tools.push((&call.tool, 1)) }
                    }
                    tools.sort_by_key(|(_, n)| -(*n as i64));
                    let count = |outcome: &str| calls.iter().filter(|call| call.outcome == outcome).count();
                    let mut row = Row::default().add(if shown { "▾ " } else { "▸ " }, NEON).bold(format!("{} call{}", many(calls.len() as i64), if calls.len() == 1 { "" } else { "s" }), SOFT);
                    row = row.add(format!("  {}", tools.iter().take(4).map(|(tool, n)| format!("{} {n}", one_line(tool))).collect::<Vec<_>>().join(", ")), DIM);
                    for (n, says, colour) in [(count("failed"), "failed", RED), (count("refused"), "refused", AMBER)] {
                        if n > 0 {
                            row = row.add(format!("  {n} {says}"), colour);
                        }
                    }
                    put(row.add(format!("  {}", span(calls.iter().filter_map(|call| call.ms).sum())), DIM), at, true, true);
                    for (n, call) in calls.iter().enumerate().filter(|_| shown) {
                        let (sign, colour) = match call.outcome.as_str() { "failed" => ("✕", RED), "refused" => ("⊘", AMBER), "stopped" => ("■", AMBER), "unfinished" => ("◐", BLUE), _ => ("·", DIM) };
                        let row = Row::default().add("  ", DIM).add(sign, colour).add(" ", DIM).fit(&one_line(&call.tool), PURPLE, 10).add(" ", DIM);
                        // The way to the session's own folder is the same in every call, and hides the name of the file.
                        let what = if meta.folder.len() > 1 { call.what.replace(&format!("{}/", meta.folder), "") } else { call.what.clone() };
                        let row = row.lit(&one_line(&what), &lit, if colour == DIM { TEXT } else { colour }, inner.saturating_sub(21), false);
                        put(row.right(&call.ms.map_or(String::new(), span), if call.wait.is_some() { AMBER } else { DIM }, 6), at + n, true, false);
                        if !open.open.contains(&call.id) {
                            continue;
                        }
                        // More than anyone reads here would only make each key slow.
                        const ENOUGH: usize = 400_000;
                        let printed = open.printed.entry(call.id).or_insert_with(|| index::cut(&ask::output(&meta, call).unwrap_or_else(|error| format!("({error})")), ENOUGH));
                        let long = width(&one_line(&what)) > inner.saturating_sub(21) || what.contains('\n');
                        let mut text = if long { wrap(&what, inner - 6) } else { Vec::new() };
                        let command = text.len();
                        text.extend(wrap(if printed.trim().is_empty() { "(printed nothing)" } else { printed.trim_end() }, inner - 6));
                        const MOST: usize = 2000;
                        for (y, line) in text.iter().take(MOST).enumerate() {
                            put(Row::default().add("    ┆ ", FAINT).lit(line, &lit, if y < command { TEXT } else { SOFT }, inner - 6, false), at + n, false, false);
                        }
                        if text.len() > MOST || call.size > printed.len() as i64 {
                            put(Row::default().add(format!("    ┆ and more, all with: sessions show {} --call {}", meta.key, call.line), DIM), at + n, false, false);
                        }
                    }
                    put(Row::default(), end - 1, false, false);
                    at = end;
                }
            }
        }
        open.pick = open.pick.min(lines.len().saturating_sub(1));
        open.lines = lines;
    }

    fn read(&mut self, w: usize, h: usize) -> Vec<Row> {
        self.lay();
        let Some(meta) = self.open.as_ref().and_then(|open| self.by_id(open.s)) else { return vec![Row::default().add("   this session is gone", DIM)] };
        let pane = self.pane(&meta).cloned();
        let Some(open) = &mut self.open else { return Vec::new() };
        let room = h.saturating_sub(2).max(1);
        open.top = open.top.min(open.lines.len().saturating_sub(room)).min(open.pick);
        if open.pick >= open.top + room {
            open.top = open.pick + 1 - room;
        }
        let (sign, colour) = mark(&meta.agent);
        let mut about = Row::default().add(format!("  {}  {}  {}", one_line(&meta.project), date(meta.start), counted(meta.calls, "call")), DIM);
        if meta.failed > 0 {
            about = about.add(format!("  {} failed", many(meta.failed)), RED);
        }
        if let Some(pane) = pane {
            let (sign, says, colour) = state(&pane.state);
            about = about.add(format!("  {sign} {says}"), colour);
        }
        let star = if self.stars.contains(&meta.key) { "★ " } else { "" };
        let head = Row::default().add(format!(" {sign} "), colour).add(star, AMBER);
        let title = w.saturating_sub(head.width + about.width + 1).max(12);
        let mut out = vec![head.bold(fit(&one_line(&meta.title), title), WHITE).join(&about), Row::default()];
        let (count, part) = (open.lines.len(), (room * room / open.lines.len().max(1)).clamp(1, room));
        let bar = if count > room { Some((room - part) * open.top / (count - room)) } else { None };
        for y in 0..room {
            let n = open.top + y;
            let mut row = Row::default();
            if let Some(line) = open.lines.get(n) {
                self.spots.push((y + 4, 0, w.saturating_sub(2), Spot::Line(n)));
                let on = n == open.pick;
                let text = Row::default().join(&line.row).to(w.saturating_sub(6).clamp(20, 140));
                row = row.add(if on { "▎  " } else { "   " }, NEON).join(&if on { text.picked() } else { text });
            }
            if bar.is_some_and(|at| y >= at && y < at + part) {
                row = row.to(w.saturating_sub(1)).add("┃", PURPLE);
            }
            out.push(row);
        }
        out
    }

    fn jump_to(&mut self, id: i64) {
        self.lay();
        let Some(open) = &mut self.open else { return };
        let Some(at) = open.items.iter().position(|item| id_of(item) == id) else { return };
        open.show(at, true);
        self.lay();
        if let Some(open) = &mut self.open {
            open.stand(at, true);
        }
    }

    /// To the next item that is wanted, from where one stands.
    fn jump(&mut self, back: bool, wanted: &dyn Fn(&Item, &HashMap<i64, String>) -> bool) -> bool {
        self.lay();
        let Some(open) = &mut self.open else { return false };
        let here = open.lines.get(open.pick).map_or(0, |line| line.item);
        let on_block = open.lines.get(open.pick).is_some_and(|line| line.block);
        let next = if back { (0..here).rev().find(|n| wanted(&open.items[*n], &open.printed)) } else { (here + if on_block { 0 } else { 1 }..open.items.len()).find(|n| wanted(&open.items[*n], &open.printed)) };
        let Some(at) = next else { return false };
        let failed = matches!(&open.items[at], Item::Call(call) if call.outcome == "failed");
        open.show(at, failed);
        self.lay();
        if let Some(open) = &mut self.open {
            open.stand(at, false);
        }
        true
    }

    /// The next place of a word in the open session, also in what was printed.
    fn next_found(&mut self) {
        let Some(open) = &mut self.open else { return };
        let word = open.find.clone().unwrap_or_default().to_lowercase();
        if word.trim().is_empty() {
            return;
        }
        // A new word may stand where the mark already is.
        let past = usize::from(std::mem::replace(&mut open.found, word.clone()) == word);
        let (s, query) = (open.s, Wish::read(&format!("\"{word}\"")).query());
        // The index knows which calls printed it. The word itself decides, since the index does not see signs such as / or -.
        let ids: HashSet<i64> = query.and_then(|(query, _)| {
            let mut ask = self.db.prepare("select w.rowid from words w where w.words match ?1 and w.rowid in (select id from calls where s=?2 union all select id from said where s=?2)").ok()?;
            ask.query_map(rusqlite::params![query, s], |row| row.get(0)).ok()?.collect::<Result<_, _>>().ok()
        }).unwrap_or_default();
        let Some(meta) = self.by_id(s) else { return };
        let printed = |call: &Call| call.size > 0 && ask::output(&meta, call).is_ok_and(|text| find(&text, &word).is_some());
        let id = {
            let Some(open) = &self.open else { return };
            let from = open.lines.get(open.pick).map_or(0, |line| line.item) + past;
            let order = || (from..open.items.len()).chain(0..from.min(open.items.len())).map(|n| &open.items[n]);
            let known = order().find(|item| match item {
                Item::Said { text, .. } => find(text, &word).is_some(),
                Item::Call(call) => find(&call.what, &word).is_some() || ids.contains(&call.id) && printed(call),
            });
            // The index knows whole words. A part of one is only found by looking at all that was printed.
            let until = Instant::now() + Duration::from_secs(3);
            known.or_else(|| order().take_while(|_| Instant::now() < until).find(|item| matches!(item, Item::Call(call) if printed(call)))).map(id_of)
        };
        match id {
            Some(id) => {
                if let Some(open) = &mut self.open {
                    open.laid = 0;
                }
                self.jump_to(id)
            }
            None => self.note = "not in this session".into(),
        }
    }

    fn toggle(&mut self) {
        self.lay();
        let Some(open) = &mut self.open else { return };
        let Some(line) = open.lines.get(open.pick).cloned() else { return };
        let id = id_of(&open.items[line.item]);
        if line.block {
            // Up to three calls are shown until they are closed. More are closed until they are opened.
            let long = open.items[line.item..].iter().take_while(|item| matches!(item, Item::Call(_))).count() > 3;
            let set = if long { &mut open.open } else { &mut open.shut };
            let id = if long { -id } else { id };
            if !set.remove(&id) {
                set.insert(id);
            }
        } else if !open.open.remove(&id) {
            open.open.insert(id);
        }
        open.laid = 0;
        self.lay();
        if let Some(open) = &mut self.open {
            open.pick = open.lines.iter().position(|one| one.item == line.item && one.block == line.block && one.head).unwrap_or(open.pick);
        }
    }

    // Numbers

    fn scrolled(&mut self, body: impl FnOnce(&mut View, usize) -> Vec<Row>, w: usize, h: usize) -> Vec<Row> {
        let rows = body(self, w);
        self.down = self.down.min(rows.len().saturating_sub(h));
        let down = self.down;
        self.spots.retain_mut(|(y, _, _, spot)| {
            if matches!(spot, Spot::Range(_)) {
                *y = (*y + 2).wrapping_sub(down);
                return *y >= 2;
            }
            true
        });
        rows.into_iter().skip(down).take(h).collect()
    }

    fn ranges(&mut self) -> Row {
        let mut row = Row::default().add("  ", DIM);
        for (n, (name, _)) in RANGES.iter().enumerate() {
            self.spots.push((1, row.width, row.width + name.len() + 2, Spot::Range(n)));
            row = if n == self.range { row.join(&Row::on(Some(PICK)).bold(format!(" {name} "), WHITE)) } else { row.add(format!(" {name} "), DIM) };
        }
        for (name, value) in [("project", self.wish.project.clone()), ("agent", self.wish.agent.clone()), ("days", self.wish.days.map(|days| days.ceil().to_string()))] {
            if let Some(value) = value {
                row = row.add(format!("   {name} "), DIM).add(value, PURPLE);
            }
        }
        row
    }

    fn insights(&mut self, w: usize) -> Vec<Row> {
        let mut out = vec![Row::default(), self.ranges(), Row::default()];
        let Some(facts) = &self.facts else { return with(out, Row::default().add("   counting ...", DIM)) };
        let failed = 100.0 * facts.failed as f64 / facts.calls.max(1) as f64;
        out.extend(figures(w, &[("sessions", many(facts.sessions), WHITE), ("helpers", many(facts.helpers), WHITE), ("calls", many(facts.calls), WHITE), ("failed", format!("{failed:.1}%"), RED), ("refused", many(facts.refused), AMBER), ("waited", span(facts.waited), AMBER), ("tokens written", many(facts.tokens[1]), BLUE)]));
        out.push(Row::default());
        let days: Vec<(i64, [f64; 3])> = facts.days.iter().map(|(day, n)| (*day, n.map(|n| n as f64))).collect();
        out.extend(chart("calls", w, &days, Some(&facts.bad), self.days(), |n| many(n as i64)));
        out.push(Row::default());
        let one = w < 112;
        let half = if one { w.saturating_sub(4) } else { (w - 6) / 2 };
        let mut left = vec![Row::default().bold("when you write", SOFT)];
        let most = facts.hours.values().copied().max().unwrap_or(1) as f64;
        let cell = if half >= 54 { 2 } else { 1 };
        left.push(Row::default().add("     ", DIM).add((0..24).step_by(3).map(|hour| fit(&hour.to_string(), 3 * cell)).collect::<String>(), DIM));
        for (n, name) in WEEK.iter().enumerate() {
            let mut row = Row::default().fit(name, DIM, 5);
            for hour in 0..24 {
                let count = facts.hours.get(&(n as i64, hour)).copied().unwrap_or(0);
                row = if count > 0 { row.add("█".repeat(cell), mix((52, 20, 82), NEON, (count as f64 / most).sqrt())) } else { row.add("·".repeat(cell), FAINT) };
            }
            left.push(row);
        }
        left.push(Row::default());
        left.extend(bars("what fails most", half, RED, facts.fails.iter().take(10).map(|(what, agent, n)| (what.clone(), *n as f64, format!("{}  {agent}", many(*n)), Some(mark(agent).1)))));
        let share = |n: i64, bad: i64| format!("{}  {}% failed", many(n), 100 * bad / n.max(1));
        let mut right = bars("projects, by calls", half, PURPLE, facts.projects.iter().take(10).map(|(name, n, bad)| (name.clone(), *n as f64, share(*n, *bad), None)));
        right.extend(bars("tools", half, BLUE, facts.tools.iter().take(10).map(|(name, n, bad)| (name.clone(), *n as f64, share(*n, *bad), None))));
        right.extend(bars("waiting", half, AMBER, facts.waits.iter().map(|(name, ms, n)| (name.clone(), *ms as f64, format!("{}  {} times", span(*ms), many(*n)), None))));
        out.extend(columns(left, right, half, one));
        out
    }

    fn usage(&mut self, w: usize) -> Vec<Row> {
        let mut out = vec![Row::default(), self.ranges(), Row::default()];
        let Some(facts) = &self.facts else { return with(out, Row::default().add("   counting ...", DIM)) };
        out.extend(figures(w, &[("at list prices", dollars(facts.cost), GREEN), ("input", many(facts.tokens[0]), WHITE), ("read from the cache", many(facts.tokens[3]), WHITE), ("written to the cache", many(facts.tokens[2]), WHITE), ("output", many(facts.tokens[1]), BLUE)]));
        out.push(Row::default().add(format!("   What the tokens would cost at the makers' prices of 25 Dec 2026. A plan costs something else.{}", if facts.unpriced > 0 { format!(" {} tokens have no known price.", many(facts.unpriced)) } else { String::new() }), DIM));
        out.push(Row::default());
        let days: Vec<(i64, [f64; 3])> = facts.cost_days.iter().map(|(day, n)| (*day, *n)).collect();
        out.extend(chart("dollars", w, &days, None, self.days(), dollars));
        out.push(Row::default());
        let one = w < 112;
        let half = if one { w.saturating_sub(4) } else { (w - 6) / 2 };
        let left = bars("models", half, BLUE, facts.models.iter().take(14).map(|(name, tokens, cost)| (if name.is_empty() { "unknown".into() } else { name.clone() }, cost.unwrap_or(0.0), format!("{}  {} out", cost.map_or("no price".into(), dollars), many(tokens[1])), Some(if name.starts_with("gpt") { BLUE } else { PINK }))));
        let mut right = bars("projects", half, PURPLE, facts.spenders.iter().take(14).map(|(name, tokens, cost)| (name.clone(), *cost, format!("{}  {} out", dollars(*cost), many(tokens[1])), None)));
        let all = self.all.read().unwrap();
        let since = self.days().map_or(0, |days| now() - days * 86_400_000);
        let mut dear: Vec<(&Meta, f64)> = all.iter().filter(|meta| meta.end >= since && self.wish.takes(meta, now())).filter_map(|meta| Some((meta, meta.cost?))).collect();
        dear.sort_by(|a, b| b.1.total_cmp(&a.1));
        right.extend(bars("the dearest sessions", half, GREEN, dear.iter().take(10).map(|(meta, cost)| (one_line(&meta.title), *cost, format!("{}  {}", dollars(*cost), one_line(&meta.project)), None))));
        out.extend(columns(left, right, half, one));
        out
    }

    // Keys

    fn key(&mut self, key: Key) -> bool {
        self.touched = true;
        self.asked = false;
        let note = std::mem::take(&mut self.note);
        if self.is_long(&note) && matches!(key, Key::Esc) {
            return true; // Escape puts the message away and does not end the viewer.
        }
        let finding = self.screen == Screen::Read && self.open.as_ref().is_some_and(|open| open.find.is_some());
        match (&key, self.screen) {
            (Key::Ctrl('c'), _) => return false,
            (Key::Ctrl('z' | 'l'), _) => {}
            (Key::Help, _) if self.screen != Screen::Help => self.help(),
            (Key::Click(x, y), _) => self.click(*x, *y),
            (Key::Wheel(by), _) => self.go(*by, true),
            (Key::Up, _) => self.go(-1, false),
            (Key::Down, _) => self.go(1, false),
            (Key::PageUp, _) => self.go(-(self.size.1 as i64 - 6).max(1), false),
            (Key::PageDown, _) => self.go((self.size.1 as i64 - 6).max(1), false),
            (Key::Home, _) => self.go(i64::MIN / 2, false),
            (Key::End, _) => self.go(i64::MAX / 2, false),
            (Key::Ctrl('o'), Screen::List | Screen::Read) => return self.there(),
            (Key::Ctrl('s'), Screen::List | Screen::Read) => self.star(),
            _ if finding => self.find_key(key),
            (Key::Tab, _) => self.show(match self.screen { Screen::List | Screen::Read => Screen::Insights, Screen::Insights => Screen::Usage, _ => Screen::List }),
            (Key::BackTab, _) => self.show(match self.screen { Screen::List | Screen::Read => Screen::Usage, Screen::Usage => Screen::Insights, _ => Screen::List }),
            (Key::Esc, Screen::List) => {
                if self.wish_text.is_empty() {
                    return false;
                }
                self.typed(String::new());
            }
            (Key::Esc, Screen::Help) => self.screen = self.back,
            (Key::Esc, _) => self.screen = Screen::List,
            (_, Screen::Read) => match key {
                Key::Enter | Key::Char(' ') => self.toggle(),
                Key::Char('j') => self.go(1, false),
                Key::Char('k') => self.go(-1, false),
                Key::Char('g') => self.go(i64::MIN / 2, false),
                Key::Char('G') => self.go(i64::MAX / 2, false),
                Key::Char(c @ ('n' | 'p')) => {
                    let found = self.jump(c == 'p', &|item, _| matches!(item, Item::Said { who: 0, .. }));
                    if !found {
                        self.note = "no more of your messages".into();
                    }
                }
                Key::Char(c @ ('f' | 'F')) => {
                    let found = self.jump(c == 'F', &|item, _| matches!(item, Item::Call(call) if call.outcome == "failed"));
                    if !found {
                        self.note = "no more failures".into();
                    }
                }
                Key::Char('/') => {
                    if let Some(open) = &mut self.open {
                        open.find = Some(String::new());
                    }
                }
                Key::Char('?') => self.help(),
                Key::Char('q') => self.screen = Screen::List,
                _ => {}
            },
            (Key::Left | Key::Right, Screen::Insights | Screen::Usage) => self.span(if key == Key::Left { self.range.saturating_sub(1) } else { (self.range + 1).min(RANGES.len() - 1) }),
            (Key::Right | Key::Left, Screen::List) => {
                if let Some(meta) = self.picked() {
                    let s = if meta.helper { meta.parent.as_ref().and_then(|parent| self.all.read().unwrap().iter().find(|one| one.key == *parent).map(|one| one.s)).unwrap_or(meta.s) } else { meta.s };
                    if key == Key::Right { self.unfolded.insert(s); } else { self.unfolded.remove(&s); }
                    self.choose(Some(if key == Key::Right { meta.s } else { s }));
                }
            }
            (Key::Enter, Screen::List) => {
                self.asked = self.rows.is_empty() && !self.lit.is_empty() && (self.took.is_none() || !self.whole);
                self.enter();
            }
            (Key::Ctrl('r'), Screen::List) => {
                self.every = !self.every;
                let picked = self.picked().map(|meta| meta.s);
                self.choose(picked);
                self.note = if self.every { "with runs of programs and helpers".into() } else { "only sessions you sat at".into() };
            }
            (Key::Back | Key::Ctrl('h'), _) => {
                let mut text = self.wish_text.clone();
                text.pop();
                self.typed(text);
            }
            (Key::Ctrl('w'), _) => {
                let text = self.wish_text.trim_end().rsplit_once(' ').map_or(String::new(), |(rest, _)| format!("{rest} "));
                self.typed(text);
            }
            (Key::Ctrl('u'), _) => self.typed(String::new()),
            (Key::Char('?'), _) if self.wish_text.is_empty() => self.help(),
            (Key::Char(c), _) => self.typed(format!("{}{c}", self.wish_text)),
            (Key::Text(text), _) => self.typed(format!("{}{}", self.wish_text, index::line_of(text, 500))),
            _ => {}
        }
        true
    }

    fn find_key(&mut self, key: Key) {
        let Some(open) = &mut self.open else { return };
        let Some(text) = &mut open.find else { return };
        match key {
            Key::Char(c) => text.push(c),
            Key::Text(more) => text.push_str(&index::line_of(&more, 500)),
            Key::Back | Key::Ctrl('h') => {
                text.pop();
            }
            Key::Ctrl('u') => text.clear(),
            Key::Enter => return self.next_found(),
            Key::Esc => {
                open.find = None;
                open.found.clear();
            }
            _ => return,
        }
        open.laid = 0;
    }

    fn help(&mut self) {
        (self.back, self.screen, self.down) = (self.screen, Screen::Help, 0);
    }

    fn show(&mut self, screen: Screen) {
        self.down = 0;
        self.screen = screen;
        if matches!(screen, Screen::Insights | Screen::Usage) {
            self.ask_facts();
        }
    }

    fn span(&mut self, range: usize) {
        if range != self.range {
            self.range = range;
            self.ask_facts();
        }
    }

    /// Moves by so many lines. The wheel moves what is seen, the keys move the mark.
    fn go(&mut self, by: i64, wheel: bool) {
        let moved = |at: usize, all: usize| (at as i64).saturating_add(by).clamp(0, all.saturating_sub(1) as i64) as usize;
        let room = self.size.1.saturating_sub(3);
        match self.screen {
            Screen::List if wheel => {
                self.top = moved(self.top, self.rows.len().saturating_sub(room) + 1);
                self.pick = self.pick.clamp(self.top, (self.top + room).saturating_sub(1).max(self.top)).min(self.rows.len().saturating_sub(1));
            }
            Screen::List => self.pick = moved(self.pick, self.rows.len()),
            Screen::Read => {
                self.lay();
                let Some(open) = &mut self.open else { return };
                if wheel {
                    let room = room.saturating_sub(2).max(1);
                    open.top = moved(open.top, open.lines.len().saturating_sub(room) + 1);
                    open.pick = open.pick.clamp(open.top, open.top + room - 1).min(open.lines.len().saturating_sub(1));
                } else {
                    open.pick = moved(open.pick, open.lines.len());
                }
            }
            _ => self.down = moved(self.down, usize::MAX / 4),
        }
    }

    fn click(&mut self, x: usize, y: usize) {
        let Some(spot) = self.spots.iter().find(|(row, from, to, _)| *row == y && x >= *from && x < *to).map(|spot| spot.3) else { return };
        match spot {
            Spot::Screen(screen) => self.show(screen),
            Spot::Range(range) => self.span(range),
            Spot::Session(n) if n == self.pick => self.enter(),
            Spot::Session(n) => self.pick = n,
            Spot::Line(n) => {
                if let Some(open) = &mut self.open {
                    open.pick = n;
                }
                self.toggle();
            }
        }
    }

    fn here(&self) -> Option<Meta> {
        if self.screen == Screen::Read { self.open.as_ref().and_then(|open| self.by_id(open.s)) } else { self.picked() }
    }

    fn star(&mut self) {
        let Some(meta) = self.here() else { return };
        let on = !self.stars.contains(&meta.key);
        match ask::star(&self.stars_at, &meta.key, on) {
            Ok(()) => self.stars = ask::stars(&self.stars_at),
            Err(error) => self.note = format!("the star can't be kept: {error}"),
        }
    }

    fn there(&mut self) -> bool {
        let Some(meta) = self.here() else { return true };
        let pane = self.pane(&meta);
        self.note = match (&self.ph, resume(&meta)) {
            _ if meta.helper => "a helper has no session to go on with".into(),
            (_, None) => "this session has no id that one could go on with".into(),
            // ph opens no session of Copilot.
            (Some(ph), _) if pane.is_some() || meta.agent != "copilot" => match ph.go(&meta.key, pane) {
                Ok(_) if ph.popup() => return false,
                Ok(there) => there,
                Err(error) => one_line(&error),
            },
            // In two lines, broken where a shell goes on, so that a copy of both still runs.
            (_, Some(command)) => one_line(&command).rsplit_once(" && ").map_or_else(|| one_line(&command), |(folder, go)| format!("{folder} &&\n{go}")),
        };
        true
    }
}

impl Open {
    /// Opens what hides an item, and the item itself if it has something to show.
    fn show(&mut self, at: usize, whole: bool) {
        let id = id_of(&self.items[at]);
        if let Item::Call(_) = self.items[at] {
            let first = (0..=at).rev().take_while(|n| matches!(self.items[*n], Item::Call(_))).last().unwrap_or(at);
            self.open.insert(-id_of(&self.items[first]));
            self.shut.remove(&id_of(&self.items[first]));
        }
        if whole {
            self.open.insert(id);
        }
        self.laid = 0;
    }

    /// Stands on an item, or on the first line of it that is lit.
    fn stand(&mut self, at: usize, on_lit: bool) {
        let Some(head) = self.lines.iter().position(|line| line.item == at && line.head && !line.block) else { return };
        let lit = self.lines[head..].iter().take_while(|line| line.item == at).position(|line| on_lit && line.row.is_lit());
        self.pick = head + lit.unwrap_or(0);
        self.top = head.saturating_sub(4);
        if self.pick > self.top + 20 {
            self.top = self.pick - 8;
        }
    }
}

fn last_line(items: &[Item]) -> i64 {
    // A call that ends changes no line of its own, so what is unfinished counts too.
    items.iter().map(|item| match item { Item::Said { line, .. } => *line, Item::Call(call) => call.line * 2 + (call.outcome == "unfinished") as i64 }).sum()
}

fn id_of(item: &Item) -> i64 {
    match item {
        Item::Said { id, .. } => *id,
        Item::Call(call) => call.id,
    }
}

fn with(mut rows: Vec<Row>, row: Row) -> Vec<Row> {
    rows.push(row);
    rows
}

/// Big numbers in one line, or more where the pane is narrow.
fn figures(w: usize, all: &[(&str, String, Colour)]) -> Vec<Row> {
    let mut out = vec![Row::default().add("   ", DIM)];
    for (name, value, colour) in all {
        let long = width(name) + width(value) + 5;
        if out[out.len() - 1].width + long > w && out[out.len() - 1].width > 3 {
            out.push(Row::default().add("   ", DIM));
        }
        let row = out.pop().unwrap_or_default();
        out.push(row.bold(value.clone(), *colour).add(format!(" {name}    "), DIM));
    }
    out
}

/// A bar for each day or, where there are more days than room, for so many days.
fn chart(what: &str, w: usize, days: &[(i64, [f64; 3])], bad: Option<&std::collections::BTreeMap<i64, i64>>, range: Option<i64>, say: impl Fn(f64) -> String) -> Vec<Row> {
    let today = index::day_hour(now()).0;
    let first = range.map_or(days.first().map_or(today, |day| day.0), |range| today - range + 1);
    let count = (today - first + 1).max(1) as usize;
    let room = w.saturating_sub(12).max(10);
    let per = count.div_ceil(room / 2);
    let bins = count.div_ceil(per);
    let wide = (room / bins).clamp(2, 9);
    let mut sums = vec![[0.0; 3]; bins];
    let mut bads = vec![0i64; bins];
    // From the end, so that the last bar is whole.
    let bin = |day: i64| (bins as i64 - 1 - (today - day) / per as i64).clamp(0, bins as i64 - 1) as usize;
    for (day, n) in days.iter().filter(|(day, _)| *day >= first && *day <= today) {
        for (sum, n) in sums[bin(*day)].iter_mut().zip(n) {
            *sum += n;
        }
    }
    for (day, n) in bad.into_iter().flatten().filter(|(day, _)| **day >= first && **day <= today) {
        bads[bin(*day)] += n;
    }
    let top = sums.iter().map(|n| n.iter().sum::<f64>()).fold(0.0, f64::max).max(1e-9);
    let mut head = Row::default().add("  ", DIM).bold(format!("{what} {}", match per { 1 => "a day".into(), 7 => "a week".into(), n => format!("in {n} days") }), SOFT).add("   ", DIM);
    for (name, sign, colour) in AGENTS {
        head = head.add(format!("{sign} {name}  "), colour);
    }
    let mut out = vec![head];
    const TALL: usize = 7;
    for y in (0..TALL).rev() {
        let (low, high) = (y as f64 / TALL as f64 * top, (y + 1) as f64 / TALL as f64 * top);
        let mut row = if y == TALL - 1 || y == TALL / 2 { Row::default().right(&say(high), DIM, 9).add(" ", DIM) } else { Row::default().to(10) };
        for n in &sums {
            let total: f64 = n.iter().sum();
            let (mut at, mut colour) = (0.0, DIM);
            for (part, (_, _, own)) in n.iter().zip(AGENTS) {
                if low >= at && low < at + part {
                    colour = own;
                }
                at += part;
            }
            let part = ((total - low) / (high - low)).clamp(0.0, 1.0);
            let step = if total > 0.0 && y == 0 { (part * 8.0).round().max(1.0) } else { (part * 8.0).round() } as usize;
            row = row.add([" ", "▁", "▂", "▃", "▄", "▅", "▆", "▇", "█"][step].repeat(wide - 1), colour).add(" ", DIM);
        }
        out.push(row);
    }
    // Dates under every so many bars, as many as fit.
    let every = (7usize).div_ceil(wide);
    let mut dates = Row::default().to(10);
    let mut last_month = 0;
    for n in (0..bins).step_by(every) {
        let (day, month) = day(today - ((bins - 1 - n) * per) as i64);
        let text = if month != last_month || per > 1 { format!("{day} {}", MONTHS[month as usize - 1]) } else { day.to_string() };
        last_month = month;
        dates = dates.fit(&text, DIM, (every * wide).min((bins - n) * wide).max(1));
    }
    out.push(dates);
    if bad.is_some() && wide >= 5 {
        let mut row = Row::default().right("failed", RED, 9).add(" ", DIM);
        for n in bads {
            row = row.fit(&if n > 0 { many(n) } else { "·".into() }, if n > 0 { RED } else { FAINT }, wide);
        }
        out.push(row);
    }
    out
}

fn bars(name: &str, w: usize, colour: Colour, all: impl Iterator<Item = (String, f64, String, Option<Colour>)>) -> Vec<Row> {
    let all: Vec<_> = all.collect();
    let mut out = vec![Row::default().bold(name, SOFT)];
    let most = all.iter().map(|one| one.1).fold(0.0, f64::max).max(1e-9);
    let label = all.iter().map(|one| width(&one_line(&one.0))).max().unwrap_or(0).clamp(8, (w / 3).max(8));
    let says = all.iter().map(|one| width(&one.2)).max().unwrap_or(0).min(w / 2);
    let room = w.saturating_sub(label + says + 3).max(4);
    for (what, n, say, own) in &all {
        let long = n / most * room as f64;
        let part = ["", "▏", "▎", "▍", "▌", "▋", "▊", "▉"][((long.fract() * 8.0) as usize).min(7)];
        let bar = format!("{}{part}", "█".repeat(long as usize));
        let bar = if bar.is_empty() && *n > 0.0 { "▏".into() } else { bar };
        out.push(Row::default().fit(&if what.trim().is_empty() { "?".into() } else { one_line(what) }, TEXT, label).add(" ", DIM).fit(&bar, own.unwrap_or(colour), room + 1).fit(say, DIM, says));
    }
    if all.is_empty() {
        out.push(Row::default().add("nothing", FAINT));
    }
    out.push(Row::default());
    out
}

fn columns(left: Vec<Row>, right: Vec<Row>, half: usize, one: bool) -> Vec<Row> {
    let shift = |row: &Row| Row::default().add("  ", DIM).join(row);
    if one {
        return left.iter().chain([&Row::default()]).chain(&right).map(shift).collect();
    }
    (0..left.len().max(right.len())).map(|n| {
        let row = left.get(n).map_or(Row::default(), shift).to(half + 4);
        right.get(n).map_or(row.clone(), |right| row.join(right))
    }).collect()
}

fn help(w: usize) -> Vec<Row> {
    let all: &[(&str, &[(&str, &str)])] = &[
        ("Search", &[
            ("any words", "sessions that have all of them, in what was said, run or printed. The last word matches while you type it"),
            ("\"two words\"", "these words, one after the other"),
            ("p:name  a:codex  d:7", "only this project, this agent, the last 7 days. Also d:12h and d:2w"),
            ("is:starred  is:live", "also is:failed, is:helper and is:all. Beginnings are enough: is:s"),
        ]),
        ("List", &[
            ("⏎", "read the session, at the place that was found"), ("→ ←", "show its helpers, hide them"), ("^S", "a star, or no star"),
            ("^O", "in ph: to its pane, or on with it in a new tab. Elsewhere: the command for it"), ("^R", "also runs of programs and all helpers"),
        ]),
        ("Reading", &[
            ("⏎", "open or close what the mark is on: calls, what a call printed, a long message"), ("n p", "your next message, the one before"), ("f F", "the next failure, the one before"),
            ("/", "find in this session, also in what was printed. ⏎ goes to the next place"), ("g G", "the beginning, the end. At the end it follows a live session"), ("esc q", "back to the list"),
        ]),
        ("Signs", &[
            ("◆ ▣ »", "Claude Code, Codex, Copilot"), ("● ◐ ✓ ✕", "in ph: waits for you, works, done and not seen, ended with an error"), ("·  ↳", "a run without a person, a helper that an agent started"),
            ("✕ ⊘", "in a session: a call that failed, a call that you or a rule refused"), ("▸ ▾", "closed, open"),
            ("numbers", "calls, or how often it was found, then failures, then how long ago"),
        ]),
        ("Everywhere", &[("⇥", "sessions, insights, usage"), ("F1 ?", "this page. ? does it only where no word is typed"), ("^C", "ends the viewer"), ("click", "chooses, a second click opens. The wheel moves")]),
    ];
    let mut out = vec![Row::default()];
    for (name, keys) in all {
        out.push(Row::default().bold(format!("  {name}"), SOFT));
        for (key, says) in *keys {
            for (n, line) in wrap(says, w.saturating_sub(30).clamp(20, 100)).into_iter().enumerate() {
                out.push(Row::default().add("    ", DIM).fit(if n == 0 { key } else { "" }, NEON, 24).add(line, TEXT));
            }
        }
        out.push(Row::default());
    }
    out
}
