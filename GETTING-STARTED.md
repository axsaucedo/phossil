# Getting started with sessions and the friction skill

**What was checked:** no fresh reader has been through this version yet. The commands on made-up sessions were run on 26 December 2026. Whatever was not run says so beside it.

## 1. What it is

`sessions` is one program that finds, shows and counts everything you did with Claude Code, Codex and Copilot on this Mac. You use it as a viewer in a terminal pane, and an agent uses the same program as a command that answers with data. The friction skill stands beside it: a page of instructions with which an agent reads the sessions of one project and says what keeps costing time, why, and what exact change would stop it.

This is the viewer with a search over made-up sessions:

![A search in the viewer](docs/pictures/search.png)

## 2. The idea, and the big decisions

**Think of Spotlight, for your agents.** Your files stay where they are. Something reads them once, keeps an index, and from then on finds any word at once. `sessions` is that for the session files that your agents write anyway. It never changes them and it sends nothing anywhere.

There are two halves, and the line between them matters most. **Finding and counting is done by a program,** which is fast, free and gives the same answer each time. **Saying why something goes wrong is done by a model,** since it needs reading and judgement. No model is in the program.

![The parts and what flows between them](docs/pictures/diagram-parts.png)

```mermaid
flowchart TD
    files["Session files<br/>Claude Code, Codex, Copilot write them"]
    readers["The readers<br/>from your agent_data, in Rust"]
    index[("The index<br/>one SQLite file on this Mac")]
    sessions["sessions<br/>one program"]
    ph["ph<br/>which panes are live, which one waits"]
    pane["The viewer in a pane<br/>for you"]
    json["Answers as JSON or Markdown<br/>for agents and scripts"]
    skill["The friction skill<br/>a page of instructions and a small script"]
    model["Your agent, a model<br/>reads and judges"]
    report["A report<br/>cause and one exact change"]
    files --> readers
    readers -->|new records| index
    index --> sessions
    files -->|whole outputs, when opened| sessions
    ph -->|live or waiting| sessions
    sessions --> pane
    sessions --> json
    files -->|one project, cut short| skill
    skill --> model
    model --> report
```

**What is ours and what is borrowed.** The program is about 3,400 lines of Rust: the index, the search, the screens and the way they are drawn. The code that understands the files of the three agents is in your own project agent_data, and was extended for this. Borrowed are SQLite, a small database that lives in one file, with its text search, and three small Rust libraries. The skill is a page of text and a Python script of about 70 lines.

These decisions shape everything else.

1. **A viewer first, and the friction analysis as a skill.** Version 1 did it the other way round: a program that counted failures and tried to name the causes. It lost on evidence. On sets of sessions with known causes the program found 6 of 16, and an agent that read the sessions found up to 16. Counting shows what fails, rarely why.

2. **Our own viewer, not AgentsView.** AgentsView is a finished viewer in the browser, and it was my first proposal. You turned it down because you live in a terminal, in ph. What we gain is live panes: which agent waits for you, and one key to go there. What we lose is its long list of other agents and its features that use a model.

3. **Rust, not Python.** The trial version was 500 lines of Python and worked. Rust won since it gives one file with nothing beside it, ph is written in it, and the code of agent_data is too, so it is built in and not called from outside. The price is more code, and about 40 seconds for a build.

4. **SQLite for the index, not DuckDB.** DuckDB is what agent_data is made for, so it was the natural choice. It lost for two reasons: only one program at a time can have the file open while one writes, so two viewers would block each other, and it looks through all text for each search. SQLite answers in 4 to 67 milliseconds on your whole history. DuckDB stays the better tool for questions of your own in SQL.

5. **One reader for both projects.** The code that reads session files is a part of agent_data that both the DuckDB extension and the viewer use. The other option was a copy in this project. It lost, since agents change their formats often and each change would have to be mended twice. The price is that this project can't be built without that one.

6. **Search everything, store the long outputs once.** The trial kept only the beginning and end of what a command printed. That lost the word that names the error in 6% of failed calls. Now every word can be found, and the text of an output stays in the session file, from where it is fetched when you open it. The index still takes about 4 GB for tens of GB.

7. **A command now, a ph plugin later.** It runs in any terminal, and in ph it asks which panes are live. The option that lost was to wait until ph has plugins.

8. **No fence around what it reads.** You decided that. It reads all sessions. That is safe as long as it stays a program without a connection. It is a different matter for the skill: what the skill reads goes to the company whose model you use.

## 3. The interface

**What kind of thing is it?** A command. There is no SDK, no library to import, no server and no background process. A script or an agent starts `sessions`, gets an answer, and the program ends. The answer is JSON, which is plain data that every language can read, or Markdown.

| Command | What it does | Who uses it |
|---|---|---|
| `sessions` | opens the viewer in this pane. F1 lists all keys | you |
| `sessions find WORDS` | lists the sessions that have all of these words | agents, scripts |
| `sessions show ID` | one session from beginning to end. The first letters of the id are enough | agents, scripts |
| `sessions show ID --call LINE` | all that one call printed | agents, scripts |
| `sessions usage` | tokens, and what they would cost, by model and project | both |
| `sessions index` | reads what is new and says how much there is | rarely needed |

`--json` gives data for `find`, `show` and `usage`. The same filters work everywhere: `p:bakery` is a project, `a:codex` an agent, `d:7` the last 7 days, `is:failed` where a call failed.

**Is the word `sessions` known in my shell?** Not yet. Until you say yes to question 1 in part 10, use the full path, as this guide does.

**What runs the reading, and when?** Each start does. It looks which files grew, reads only what is new, and answers. While the viewer is open it does so every few seconds. Nothing runs when nothing is open.

### The smallest real example

This makes 16 made-up sessions of a bakery, a lighthouse and an orchard, so that nothing here touches yours. It takes less than a second:

```sh
make -C friction-miner try-demo
```

This asks where `make lint` failed. The two last options say: read these made-up sessions, and keep their index apart from yours. Without them it asks about your own.

```sh
viewer/target/release/sessions find "make lint" is:failed --json --limit 1 --home tmp/guide/home --index tmp/guide/index.db
```

The answer comes in one line. Here it is laid out, with the most useful fields:

```json
{
  "found": 5,
  "sessions": [{
    "id": "cefe2a1f-727d-4349-9822-cb77f4de2c08",
    "agent": "claude",
    "project": "bakery",
    "title": "raise the price of the sourdough to 5.40",
    "calls": 4,
    "failed": 1,
    "refused": 0,
    "waited_ms": 0,
    "found": { "line": 9, "passage": "make lint", "times": 1 },
    "list_price": 0.176,
    "helper_of": null
  }]
}
```

- **`found: 5`** at the top: five sessions match. Only one is listed, because of `--limit 1`.
- **`id`** is the agent's own name for the session. You give it to `show`, and it is the one with which Claude Code goes on.
- **`title`** is the first thing that you typed.
- **`calls`, `failed`, `refused`**: a call is one use of a tool, such as a command or an edit. Refused means that you or a rule said no.
- **`waited_ms`** is time in which the agent waited for you, a helper or a sleep, in thousandths of a second.
- **`found`** inside the session: the line in the session file where it was found. `show` names the same lines.
- **`list_price`** is in dollars, at the public prices of the makers. If you pay for a plan, it is not your bill.
- **`helper_of`** names the session that started this one, if it is a helper, also called a subagent.

The real answer also has the folder, the file, the branch, the times, the model, the tokens and the command to go on with the session.

**Why the line?** Because it makes a claim checkable. Line 9 can be looked up:

```sh
viewer/target/release/sessions show cefe --call 9 --home tmp/guide/home --index tmp/guide/index.db
```

```
Bash make lint
Exit code 1
make: eslint: command not found
make: *** [lint] Error 127
```

**Is it the same for all three agents?** The answer has the same shape. What the agents write down differs, for example how they mark a failed call. The readers turn that into the same words. What an agent does not write down is empty.

**And the interface of the skill?** It is a page of text that any agent can follow, in `skills/friction/SKILL.md`. What goes in is a project folder and a number of days. What comes out is one Markdown report. The skill does not use `sessions`. It has its own small reader, so that it works on a Mac where the viewer is not installed. The price is that two pieces of code have to follow each change of a format.

## 4. What building with it looks like

### By hand: what fails in more than one session?

The viewer has no screen for this question, so we build it. **Step 1:** save this as `tmp/failing.py`.

```python
import json, subprocess, sys

def ask(*words):
    program = "viewer/target/release/sessions"
    answer = subprocess.run([program, *words, "--json"], capture_output=True, text=True, check=True)
    return json.loads(answer.stdout)

folders = sys.argv[1:]
seen = {}
for session in ask("find", "is:failed", "d:14", "--limit", "500", *folders)["sessions"]:
    for item in ask("show", session["id"], *folders)["items"]:
        if item.get("outcome") == "failed":
            seen.setdefault((session["project"], item["what"][:50]), set()).add(session["id"])

for (project, what), sessions in sorted(seen.items(), key=lambda one: -len(one[1])):
    if len(sessions) > 1:
        print(len(sessions), "sessions", project, what)
```

- **`ask`** starts `sessions` with `--json` and turns the answer into Python data. This is all the connection there is.
- **`folders`** are options that you give on the command line. We use them to point it at the made-up sessions.
- **The first loop** takes each session of the last 14 days with a failure. **The second** goes through what happened in it. `items` are messages and calls in order, only calls have an `outcome`, and `what` is the command.
- **The end** prints what failed in at least two sessions, the most frequent first.

**Step 2:** run it on the made-up sessions.

```sh
python3 tmp/failing.py --home tmp/guide/home --index tmp/guide/index.db
```

```
5 sessions bakery make lint
2 sessions lighthouse pytest -q
2 sessions bakery npm test
```

**Step 3:** ask the program itself. `find "make lint" is:failed` says 5 sessions too. Without the two options the script answers about your own sessions. That was not run.

### How an agent does the same

An agent needs no script. It needs to know that the command exists, for example from one line in your instructions: "Before you work round an error, look with `sessions find` whether we had it before." Then it goes like this:

![An agent asks whether an error came up before](docs/pictures/diagram-loop.png)

```mermaid
sequenceDiagram
    participant You
    participant Agent
    participant Sessions as sessions
    participant Project as Your project
    You->>Agent: make lint fails, did we have this before?
    Agent->>Sessions: find "make lint" is:failed --json
    Sessions-->>Agent: data, 5 sessions, each with an id and the line
    Agent->>Sessions: show ID --json
    Sessions-->>Agent: data, what was said, run and how it ended
    Agent->>Sessions: show ID --call LINE
    Sessions-->>Agent: text, the whole output of that call
    Agent->>Project: reads the Makefile
    Project-->>Agent: it calls eslint, nothing installs it
    Agent-->>You: the cause, with session and line to look up
```

At each step it gets data or text, never a picture. The commands of this diagram were run, but no agent has yet been given such a line and watched. It is the trial that I would do first.

### The other way to build: change the viewer itself

The program is in `viewer/src`. A new filter, column or screen is a change there, followed by `make -C friction-miner build` and the checks of the next part. An agent sees the viewer through a small stand-in for a terminal: it sends keys and gets the screen back as text.

### Let the skill look for causes

This lets Claude Code follow the skill on the made-up bakery. It takes one to two minutes and counts towards the limits of your plan:

```sh
make -C friction-miner try-friction
```

The report is then in `tmp/friction/report.md`. In the test runs it named, among others, that `make lint` fails in all five sessions that tried it since nothing installs eslint, and gave the lines to change.

## 5. How its work is verified

![The checks and where their answers come from](docs/pictures/diagram-checks.png)

```mermaid
flowchart LR
    program["The real program<br/>in a real terminal line, on made-up sessions"]
    files["13 checks against the session files<br/>read a second time, by other code"]
    other["3 against other programs run live<br/>version 1, ccusage, ph"]
    system["3 against macOS<br/>network, terminal, speed"]
    price["1 against a published<br/>price example"]
    ours["14 against our own rule<br/>keys, screens, messages"]
    strong["Strong: the answer comes<br/>from somebody else"]
    thin["Thin: we wrote the question<br/>and the answer"]
    program --> files --> strong
    program --> other --> strong
    program --> system --> strong
    program --> price --> strong
    program --> ours --> thin
    skill["The friction skill"] --> bench["Test sets with known causes<br/>graded, 16 of 16 on the easy one"] --> thin
```

**What there is.** 34 checks start the real program in a real terminal line, press keys, and read the screen and the JSON. None tests a function by itself. They are run by hand with `make -C friction-miner check-viewer`, take about two and a half minutes, and all passed on 26 December. Nothing runs them by itself when something is pushed.

**What is strong.** For 20 of them the right answer comes from somebody else. The session files are read again by other code, tokens are compared with ccusage, a common counter, calls and failures with version 1, and macOS itself says that no connection was opened. On your real files the tokens of 14 days were within 0.005% of ccusage.

**What is thin.**

- **14 checks only compare with our own rule.** They say that the program does what we meant, not that it is right or pleasant.
- **They are hardcoded.** Each one knows a made-up session and a text that must appear. They catch what broke, and not what nobody thought of. A tester who only tried to break it found 33 faults that 25 checks had missed. 29 are mended.
- **The made-up sessions are ours.** If an agent changes its format tomorrow, all checks stay green, and the viewer quietly shows less.
- **The skill has no check that runs again.** It was graded by hand on sets with known causes. It found 16 of 16, but on a set that turned out too easy: the same agent without the skill scored nearly as well. And it was only graded on made-up problems.

**What would be better.** First, a watch on the real files: after each update of an agent, count the records that the program did not understand, without reading any text, and say so. That catches the most likely fault. Second, random sessions in place of fixed ones, compared with an independent reader. Third, for the skill: apply what it proposes and see whether the failure stops. That is the only measure that counts.

## 6. What the trials taught

| Trial | Built to test | What it taught, and the limit it found |
|---|---|---|
| Version 1, `friction` | whether counting by rules finds causes | It finds what fails, rarely why. It also read all files anew each time: a minute for 5.5 GB. It now serves as a second opinion in the checks |
| AgentsView on made-up sessions | whether a finished viewer is enough | Good screens, and the list of what a viewer needs. It missed all of 306 failures of Codex, and knows nothing of ph |
| A viewer in Python on DuckDB | whether a terminal pane can do it at all | Yes, and smoothly. The limits were two viewers at once and long outputs |
| Your whole history, only as times and counts | whether it holds at tens of thousands of files and tens of GB | Keys answer in 4 to 15 milliseconds. The first reading takes 5 to 17 minutes |
| The skill on sets with known causes | whether an agent finds the cause and not the symptom | It does if it opens the project. Without that it proposes a rule where a file should be mended |
| The made-up bakery | whether a person can try all of it safely | It showed faults in the viewer that the checks did not, such as a command that broke when it was copied |

## 7. Limits of the product

- **The first reading is long.** 5 to 17 minutes and 4 GB of disk for your history. It is done already. It comes back when the index is deleted, or when a new version changes how it is stored. Meanwhile the newest sessions can be used.
- **After a restart of the Mac the first list can take up to 5 seconds.** After that it is about one.
- **It only knows three agents.** Sessions of Cursor, Gemini or Grok do not appear at all.
- **It follows formats that nobody promises to keep.** After an update of an agent, calls or tokens may be missing without a message. The build is one day old, so this has had no time to happen. It is the limit I would worry about most.
- **It searches words, not meaning.** "Login broken" does not find "cannot sign in".
- **The number beside a search can differ** between the viewer and `sessions find`. The viewer also counts words that begin with what you typed, since you may still be typing. The command counts whole words.
- **"Waited" is a good guess.** It goes by the words of a command, such as `sleep`. A slow test does not count as waiting.
- **The skill costs tokens and has a size.** One run fits about 400 KB of shortened text. For a busy project that may be a few days and not two weeks.
- **A line number in the skill's report is that of the output,** while `show --call` wants the line of the call, usually one before. An agent that checks a quote stumbles over it once.
- **This Mac only.** Linux, ssh and a full disk were not tried.

Two limits of the last version of this guide are gone, since I counted on your files: no model of your last 30 days lacks a price, and none of your 1,652 Codex files mixes the two formats that would confuse it.

## 8. What we learned

- **Measure on the real files early, even if only counts.** Made-up outputs were far too long, and led to a limit that your real history did not need.
- **Split what a program can do from what needs a model.** All the clever rules of version 1 lost against an agent that reads.
- **The cause is in the project, not in the session.** The step that made the skill good is "open the script and look".
- **Look in your own projects first.** Two rounds of research missed that your agent_data already read these files.
- **The one who builds checks what he thought of.** The worst faults were found by agents who had not built it.
- **Text from a session is not harmless.** A name in a session file could send commands to the terminal. Now all such text is cleaned before it is drawn.

## 9. What could come next

**What you asked for.** Built: a viewer in the terminal with what AgentsView offers, live panes of ph, search in everything, agent_data as the reader, and friction as a simple skill. Not built: the ph plugin, since ph has no plugins yet, and the other agents of AgentsView, since you use these three. Search by meaning and written summaries need a model that reads your sessions, so they wait for your word.

In the order I would take them:

1. **Give agents the command,** with the one line of part 4, and see whether they stop repeating old errors. Costs almost nothing, and may be worth more than the viewer.
2. **A watch on the formats,** as in part 5.
3. **The skill on a real project of yours,** then apply one change and count for two weeks whether the failure is gone.
4. **The skill on top of `sessions`,** so that there is one reader and the line numbers agree. It would then need the viewer installed.
5. **The ph plugin,** when ph is ready for it.
6. **Search by meaning,** with a model that runs on this Mac.

**What would test it hardest:** a month of daily use by you, ten agents that ask it at the same time, a week in which an agent changes its format, and the skill on a project whose causes you know and it does not.

## 10. Decisions

**Design choices,** made on purpose: no model in the program, no connection, it never writes to a session file, one program for people and agents, all sessions and no list of allowed ones, and no server.

**Questions for you:**

1. **Should `sessions` be a command that all your agents can call?** Yes: I put it into `~/.local/bin`, and it works in every shell and for every agent. No: only you use it, by its full path. I recommend yes.
2. **Should agents look into past sessions by themselves?** Yes: one line in your global instructions, and they search before they work round an error. What they find goes to the company of their model, and it can come from another project, a private one too. No: they do so only when you ask. I recommend yes, but only within the project they work in.
3. **Should the skill be linked for Claude Code, Codex and Copilot?** Yes: "what keeps going wrong here?" starts it in any project. No: you name the file each time. I recommend yes, after you have read one report.
4. **Should the reading code be published with agent_data?** Yes: I push its branch to the public repository, others can build this project, and it is safe outside this Mac. No: it stays only on this Mac, and deleting that folder breaks the build. I recommend yes. Before a release, one command has to run that may download packages: `cargo update --workspace`.
5. **Should the viewer stay a viewer?** Yes: it shows and finds, and agents do the judging. No: it gets written summaries and grades of sessions, so a model reads them all the time and costs tokens. I recommend yes.

**Small choices:**

| Choice | How to undo it |
|---|---|
| Dollars at public prices of 25 December 2026 | the price table is one short file in the viewer |
| Version 1 is kept for the checks | delete it with the checks that compare with it |
| Runs that a script started are hidden in the list | ctrl-r shows them |
| The index is in `~/Library/Caches/agent-sessions` | delete the folder at any time, or name another with `--index` |

## 11. Where to read more

- [README.md](README.md): all keys and commands on one page.
- [The design decisions](.github/adrs/002-friction-with-agents/adrs/), and [the report](.github/adrs/002-friction-with-agents/REPORT.md) with each feature of AgentsView.
- [The skill](skills/friction/SKILL.md): what it tells an agent, one page.
- [The program](viewer/src) and [its checks](viewer/checks/check.py).
- [WALKTHROUGH.md](WALKTHROUGH.md): version 1.

To see the viewer on the made-up sessions: `make -C friction-miner try`. Type a word, Enter opens a session, Escape goes back, ctrl-c ends. On your own: `make -C friction-miner sessions`.
