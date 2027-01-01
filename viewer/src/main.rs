//! sessions: the sessions of your coding agents in a terminal pane, and the same on the command line.
mod ask;
mod cells;
mod index;
mod ph;
mod prices;
mod view;

use ask::{Item, Meta, Wish};
use index::{Homes, Index, Progress};
use serde_json::{Value, json};
use std::collections::BTreeMap;
use std::path::PathBuf;

const HELP: &str = "sessions - what you and your coding agents did: Claude Code, Codex and Copilot

  sessions [WORDS]              the viewer, in this terminal. F1 or ? helps there
  sessions find WORDS           sessions that have these words, newest first. Filters: p:name a:codex d:7 is:failed is:all
  sessions show ID              one session as Markdown. The first letters of the id are enough
                                --output adds what the calls printed, --call LINE gives one call whole
  sessions usage [FILTERS]      tokens, and what they cost at list prices, by day, model and project
  sessions index                reads what is new and says how much there is

  --json                        for programs, with find, show and usage
  --limit N                     how many sessions find gives (20)
  --claude DIR --codex DIR --copilot DIR
                                read these folders and not the usual ones. Each can be given more than once
  --home DIR                    the usual folders below DIR
  --index FILE                  the index (~/Library/Caches/agent-sessions/index.db). It can be deleted at any time
  --threads N                   how many files are read at once (4)
  --ph PROGRAM, --no-ph         who tells which sessions are live. In a pane of ph that is ph

Everything stays on this machine. The program opens no connection and only reads the files of the agents.";

struct Asked {
    words: Vec<String>,
    json: bool,
    output: bool,
    call: Option<i64>,
    limit: usize,
    setup: view::Setup,
}

fn asked() -> Result<Asked, String> {
    let var = |name: &str| std::env::var_os(name).filter(|value| !value.is_empty()).map(PathBuf::from);
    let user = var("HOME").ok_or("HOME is not set")?;
    let (mut words, mut json, mut output, mut call, mut limit, mut threads) = (Vec::new(), false, false, None, 20, 4);
    let mut homes: Vec<(&'static str, PathBuf)> = Vec::new();
    let (mut home, mut file, mut ph): (Option<PathBuf>, Option<PathBuf>, Option<ph::Ph>) = (None, None, ph::Ph::here());
    let mut args = Vec::new();
    for arg in std::env::args_os().skip(1) {
        args.push(arg.into_string().map_err(|arg| format!("{} is not text", arg.to_string_lossy()))?);
    }
    let named = args.iter().any(|arg| ["--claude", "--codex", "--copilot"].iter().any(|name| arg.starts_with(name)));
    let mut args = args.into_iter();
    while let Some(arg) = args.next() {
        let (name, given) = match arg.split_once('=') {
            Some((name, value)) if name.starts_with("--") => (name.to_string(), Some(value.to_string())),
            _ => (arg.clone(), None),
        };
        let mut value = || given.clone().or_else(|| args.next()).ok_or(format!("{name} needs a value"));
        let number = |text: String| text.parse::<usize>().map_err(|_| format!("{name} needs a number, not {text}"));
        match name.as_str() {
            "--help" | "-h" => {
                println!("{HELP}");
                std::process::exit(0);
            }
            "--version" | "-V" => {
                println!("sessions {}", env!("CARGO_PKG_VERSION"));
                std::process::exit(0);
            }
            "--json" => json = true,
            "--output" => output = true,
            "--call" => call = Some(number(value()?)? as i64),
            "--limit" => limit = number(value()?)?,
            "--threads" => threads = number(value()?)?.clamp(1, 64),
            "--claude" => homes.push(("claude", value()?.into())),
            "--codex" => homes.push(("codex", value()?.into())),
            "--copilot" => homes.push(("copilot", value()?.into())),
            "--home" => home = Some(value()?.into()),
            "--index" => file = Some(value()?.into()),
            "--ph" => ph = Some(ph::Ph(value()?)),
            "--no-ph" => ph = None,
            "--" => words.extend(args.by_ref()),
            other if other.starts_with("--") => return Err(format!("{other} is not known. sessions --help lists what is")),
            _ => words.push(arg),
        }
    }
    if homes.is_empty() {
        let base = home.clone().unwrap_or_else(|| user.clone());
        homes = vec![("claude", base.join(".claude")), ("claude-desktop", base.join("Library/Application Support/Claude")), ("codex", base.join(".codex")), ("copilot", base.join(".copilot"))];
        // Where the agents themselves are told to keep their files.
        if home.is_none() {
            for (agent, name) in [("claude", "CLAUDE_CONFIG_DIR"), ("codex", "CODEX_HOME")] {
                homes.extend(var(name).filter(|dir| *dir != base.join(format!(".{agent}"))).map(|dir| (agent, dir)));
            }
        }
    }
    let kept = if cfg!(target_os = "macos") { user.join("Library/Caches/agent-sessions") } else { var("XDG_CACHE_HOME").unwrap_or_else(|| user.join(".cache")).join("agent-sessions") };
    // Another set of sessions is another index, or each would throw the other's away.
    let usual = home.is_none() && !named;
    let index = file.clone().map(Ok).unwrap_or_else(|| if usual { Ok(kept.join("index.db")) } else { Err("other folders need an index of their own: --index FILE".to_string()) })?;
    let stars = if usual && file.is_none() { user.join(".config/agent-sessions/stars") } else { index.with_extension("stars") };
    Ok(Asked { words, json, output, call, limit, setup: view::Setup { index, stars, homes: Homes(homes), threads, ph, words: String::new() } })
}

fn main() {
    // Ends quietly when what reads its output has ended, as in sessions find x | head.
    unsafe { libc::signal(libc::SIGPIPE, libc::SIG_DFL) };
    if let Err(problem) = asked().and_then(run) {
        eprintln!("sessions: {problem}");
        std::process::exit(1);
    }
}

fn run(asked: Asked) -> Result<(), String> {
    let (command, rest) = match asked.words.split_first() {
        Some((first, rest)) if ["find", "show", "usage", "index"].contains(&first.as_str()) => (first.as_str(), rest.join(" ")),
        _ => ("", asked.words.join(" ")),
    };
    if command.is_empty() {
        if unsafe { libc::isatty(0) == 0 || libc::isatty(1) == 0 } {
            return Err("the viewer needs a terminal. sessions --help lists what works without one".into());
        }
        return view::run(view::Setup { words: rest, ..asked.setup });
    }
    let problem = |error: rusqlite::Error| format!("the index: {error}");
    let looked: Vec<String> = asked.setup.homes.0.iter().map(|(_, folder)| cells::one_line(&folder.to_string_lossy())).collect();
    let mut index = Index::new(&asked.setup.index, asked.setup.homes).map_err(|error| index::trouble(&asked.setup.index, error))?;
    let loud = unsafe { libc::isatty(2) == 1 };
    let wish = Wish::read(&rest);
    if let Some(odd) = wish.odd().filter(|_| matches!(command, "find" | "usage")) {
        return Err(format!("is:{odd} is no filter. There are is:starred, is:live, is:failed, is:helper and is:all"));
    }
    let time = wish.words.split_whitespace().find(|word| matches!(word.to_lowercase().split_once(':'), Some(("d" | "days" | "since", _))));
    if let Some(time) = time.filter(|_| command == "usage") {
        return Err(format!("{} needs a number, such as d:7, d:12h or d:2w", cells::one_line(time)));
    }
    if command == "usage" && !wish.words.trim().is_empty() {
        return Err(format!("usage counts by filters such as p: a: d: is:, not by words: {}", wish.words.trim()));
    }
    // Only ph knows it, and only the viewer asks.
    if wish.has("live") && matches!(command, "find" | "usage") {
        return Err("is:live is known only in the viewer".into());
    }
    let read = index.refresh(asked.setup.threads, &mut |Progress { done, all }| {
        if loud && all > 200 {
            eprint!("\rreading {done} of {all} files ");
        }
        true
    });
    let read = read.map_err(problem)?;
    if loud && read > 200 {
        eprintln!();
    }
    let db = &index.db;
    let metas = ask::sessions(db).map_err(problem)?;
    if metas.is_empty() && !asked.json && matches!(command, "find" | "usage") {
        eprintln!("sessions: there is no session at all in {}", looked.join(", "));
    }
    match command {
        "find" => find(db, &metas, &rest, asked.limit, asked.json, &ask::stars(&asked.setup.stars)).map_err(problem),
        "show" => show(db, &metas, rest.trim(), asked.json, asked.output, asked.call),
        "usage" => usage(db, &metas, &wish, asked.json, &ask::stars(&asked.setup.stars)).map_err(problem),
        _ => {
            let mut table: BTreeMap<&str, [i64; 5]> = BTreeMap::new();
            for meta in &metas {
                let one = table.entry(&meta.agent).or_default();
                one[if meta.helper { 1 } else if meta.attended { 0 } else { 2 }] += 1;
                one[3] += meta.calls;
                one[4] += meta.failed;
            }
            if asked.json {
                println!("{}", json!({ "read": read, "unreadable": index.unread, "agents": table.iter().map(|(agent, n)| json!({ "agent": agent, "sessions": n[0], "helpers": n[1], "runs": n[2], "calls": n[3], "failed": n[4] })).collect::<Vec<_>>() }));
            } else {
                println!("{} read. The index is {}", view::counted(read as i64, "file"), asked.setup.index.display());
                if let Some(first) = index.unread.first() {
                    println!("{} can't be read, such as {}", view::counted(index.unread.len() as i64, "file"), cells::one_line(first));
                }
                println!("{:<16}{:>10}{:>10}{:>10}{:>12}{:>10}", "agent", "sessions", "helpers", "runs", "calls", "failed");
                for (agent, n) in table {
                    println!("{agent:<16}{:>10}{:>10}{:>10}{:>12}{:>10}", n[0], n[1], n[2], n[3], n[4]);
                }
            }
            Ok(())
        }
    }
}

fn about(meta: &Meta) -> Value {
    json!({
        "id": meta.key, "agent": meta.agent, "project": meta.project, "folder": meta.folder, "branch": meta.branch, "title": cells::one_line(&meta.title), "helper_of": meta.parent, "attended": meta.attended,
        "start": meta.start, "end": meta.end, "calls": meta.calls, "failed": meta.failed, "refused": meta.refused, "waited_ms": meta.waited, "messages": meta.spoken, "model": meta.model,
        "input": meta.tokens[0], "output": meta.tokens[1], "cache_written": meta.tokens[2], "cache_read": meta.tokens[3], "list_price": meta.cost, "file": meta.path, "resume": if meta.helper { None } else { view::resume(meta) },
    })
}

fn find(db: &rusqlite::Connection, metas: &[Meta], text: &str, limit: usize, as_json: bool, stars: &std::collections::HashSet<String>) -> rusqlite::Result<()> {
    // On the command line nothing is still being typed, so the last word is whole.
    let wish = Wish::read(&format!("{text} "));
    let signs = wish.signs();
    let now = view::now();
    let chosen: BTreeMap<i64, &Meta> = metas.iter().filter(|meta| wish.takes(meta, now)).map(|meta| (meta.s, meta)).collect();
    let mut found: Vec<(&Meta, Option<ask::Hit>)> = match wish.query() {
        Some((query, _)) => ask::find(db, &query, &|s| chosen.contains_key(&s), usize::MAX, &|| false)?.0.into_iter().map(|(s, hit)| (chosen[&s], Some(hit))).filter(|(meta, _)| wish.lists(meta, Some(true), stars.contains(&meta.key), false)).collect(),
        None if signs => Vec::new(),
        None => chosen.values().filter(|meta| wish.lists(meta, None, stars.contains(&meta.key), false)).map(|meta| (*meta, None)).collect(),
    };
    found.sort_by_key(|(meta, _)| (-meta.end, meta.s));
    let (all, words) = (found.len(), wish.query().map(|(_, lit)| lit).unwrap_or_default());
    let mut list = Vec::new();
    for (meta, hit) in found.into_iter().take(limit) {
        let passage = hit.and_then(|hit| ask::item(db, hit.id)).map(|item| {
            let text = match item {
                Item::Said { text, .. } => text,
                Item::Call(call) => if cells::places(&call.what, &words).is_empty() { ask::output(meta, &call).unwrap_or_default() } else { call.what },
            };
            let from = text[..cells::best(&text, &words)].char_indices().rev().nth(60).map_or(0, |(at, _)| at);
            index::cut(&cells::one_line(&text[from..]), 200)
        });
        if as_json {
            let mut one = about(meta);
            if let (Some(hit), Some(passage)) = (hit, passage) {
                one["found"] = json!({ "times": hit.count, "line": hit.line, "passage": passage });
            }
            list.push(one);
        } else {
            println!("{}  {:<8}{:<20}{}", meta.key, meta.agent, cells::fit(&cells::one_line(&meta.project), 19), view::date(meta.end));
            println!("    {}", index::cut(&cells::one_line(&meta.title), 110));
            if let (Some(hit), Some(passage)) = (hit, passage) {
                println!("    {}× … {}", hit.count, index::cut(&passage, 110));
            }
        }
    }
    if as_json {
        println!("{}", json!({ "sessions": list, "found": all }));
    } else {
        println!("{}{}", view::counted(all as i64, "session"), if signs { ", since only letters and digits can be found".into() } else if all > limit && limit > 0 { format!(", the newest {limit} shown") } else { String::new() });
    }
    Ok(())
}

fn show(db: &rusqlite::Connection, metas: &[Meta], id: &str, as_json: bool, output: bool, line: Option<i64>) -> Result<(), String> {
    if id.is_empty() {
        return Err("show needs the id of a session. sessions find gives it".into());
    }
    let mut like: Vec<&Meta> = metas.iter().filter(|meta| meta.key == id).collect();
    if like.is_empty() {
        like = metas.iter().filter(|meta| meta.key.starts_with(id)).collect();
    }
    let meta = match like.as_slice() {
        [] => return Err(format!("no session begins with {id}")),
        [one] => *one,
        more if more.iter().all(|one| one.key == more[0].key) => more[0],
        more => return Err(format!("{} sessions begin with {id}: {}", more.len(), more.iter().take(5).map(|one| one.key.as_str()).collect::<Vec<_>>().join(", "))),
    };
    let items = ask::items(db, meta.s).map_err(|error| error.to_string())?;
    if let Some(line) = line {
        let calls: Vec<_> = items.iter().filter_map(|item| match item { Item::Call(call) if call.line == line => Some(call), _ => None }).collect();
        if calls.is_empty() {
            return Err(format!("no call on line {line} of this session"));
        }
        // Into a file it goes as it was. A terminal would do what stands in it.
        let screen = unsafe { libc::isatty(1) == 1 };
        for call in calls {
            let text = format!("{} {}\n{}", call.tool, call.what, ask::output(meta, call)?);
            println!("{}", if screen { cells::clean(&text) } else { text });
        }
        return Ok(());
    }
    let who = |who: i64| ["you", "agent", "thought", "program"][who.clamp(0, 3) as usize];
    if as_json {
        let list: Vec<Value> = items.iter().map(|item| match item {
            Item::Said { line, who: by, at, text, .. } => json!({ "line": line, "at": at, "who": who(*by), "text": text }),
            Item::Call(call) => {
                let mut one = json!({ "line": call.line, "at": call.at, "tool": call.tool, "what": call.what, "outcome": call.outcome, "refused_by": call.by, "waits": call.wait, "ms": call.ms, "printed": call.size });
                if output {
                    one["output"] = ask::output(meta, call).unwrap_or_default().into();
                }
                one
            }
        }).collect();
        let mut all = about(meta);
        all["items"] = list.into();
        println!("{all}");
        return Ok(());
    }
    println!("# {}\n", cells::one_line(&meta.title));
    println!("{}, {}, {} to {}, {}, {} failed. Session `{}`.\n", meta.agent, meta.project, view::date(meta.start), view::date(meta.end), view::counted(meta.calls, "call"), meta.failed, meta.key);
    for item in &items {
        match item {
            Item::Said { who: 2 | 3, .. } if !output => {}
            Item::Said { who: by, at, text, .. } => println!("## {}, {}\n\n{}\n", ["You", "Agent", "Thought", "Program"][(*by).clamp(0, 3) as usize], view::date(*at), cells::clean(text).trim()),
            Item::Call(call) => {
                let ended = if call.outcome == "ok" { String::new() } else { format!(" **{}**", call.outcome) };
                println!("- {}: `{}`{ended}", call.tool, index::cut(&cells::one_line(&call.what), 300).replace('`', "'"));
                if output {
                    let printed = ask::output(meta, call).unwrap_or_else(|error| format!("({error})"));
                    // A fence longer than any in the text, or the text would end it.
                    let long = printed.split(|c| c != '`').map(str::len).max().unwrap_or(0).max(2) + 1;
                    println!("\n{0}text\n{1}\n{0}", "`".repeat(long), cells::clean(&printed).trim_end());
                }
                println!();
            }
        }
    }
    Ok(())
}

fn usage(db: &rusqlite::Connection, metas: &[Meta], wish: &Wish, as_json: bool, stars: &std::collections::HashSet<String>) -> rusqlite::Result<()> {
    let today = index::day_hour(view::now()).0;
    let since = wish.days.map_or(0, |days| today - (days.ceil() as i64).max(1) + 1);
    let facts = ask::facts(db, metas, &|meta| Wish { days: None, ..wish.clone() }.takes(meta, 0) && wish.marked(meta, stars.contains(&meta.key), false), since)?;
    if as_json {
        let tokens = |n: &[i64; 4]| json!({ "input": n[0], "output": n[1], "cache_written": n[2], "cache_read": n[3] });
        println!("{}", json!({
            "tokens": tokens(&facts.tokens), "list_price": facts.cost, "tokens_without_price": facts.unpriced, "calls": facts.calls, "failed": facts.failed, "refused": facts.refused, "waited_ms": facts.waited, "sessions": facts.sessions, "helpers": facts.helpers,
            "days": facts.cost_days.iter().map(|(day, n)| json!({ "day": day, "claude": n[0], "codex": n[1], "copilot": n[2] })).collect::<Vec<_>>(),
            "models": facts.models.iter().map(|(name, n, cost)| json!({ "model": name, "tokens": tokens(n), "list_price": cost })).collect::<Vec<_>>(),
            "projects": facts.spenders.iter().map(|(name, n, cost)| json!({ "project": name, "tokens": tokens(n), "list_price": cost })).collect::<Vec<_>>(),
        }));
        return Ok(());
    }
    let line = |name: &str, n: &[i64; 4], cost: Option<f64>| println!("{}{:>10}{:>10}{:>10}{:>10}{:>12}", cells::fit(name, 30), view::many(n[0]), view::many(n[2]), view::many(n[3]), view::many(n[1]), cost.map_or("no price".into(), view::dollars));
    println!("{:<30}{:>10}{:>10}{:>10}{:>10}{:>12}", "", "input", "written", "cached", "output", "list price");
    line("all", &facts.tokens, Some(facts.cost));
    println!();
    facts.models.iter().for_each(|(name, n, cost)| line(name, n, *cost));
    println!();
    facts.spenders.iter().take(20).for_each(|(name, n, cost)| line(name, n, Some(*cost)));
    Ok(())
}
