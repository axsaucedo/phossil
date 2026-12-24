"""Groups and waiting on real sessions, against jq and a count written apart from the product. Part of live.py: it tells names of comparisons and equal or not, never a value."""
import collections
import datetime
import json
import os
import pathlib
import re
import shlex

from helper import start

HOME = pathlib.Path.home()
# One row for each dated line: file, line, time, and what jq sees on it. Commands stay in the memory of this check.
# A call: id, tool, command, in the background, the script that made it, and for a command of Codex its start.
# An end: id, failed, refused, not run, masked, in the background, and for a command of Codex its end.
SHARED = r"""def text: if type == "array" then map(select(.type? == "text") | .text) | join("\n") else . // "" end;
def masked: test("(^|\n)(FAIL|--- FAIL|make: [*]{3}|panic: |Traceback [(]most)");
fromjson? | objects | select(.timestamp) | """
CLAUDE = SHARED + r""". as $r | (input_filename | contains("/subagents/")) as $sub | [input_filename, input_line_number, .timestamp, {uuid,
  calls: [select(.type == "assistant") | .message.content | arrays | .[] | objects | select(.type == "tool_use")
    | [.id, .name, ((.input | objects | .command) // null), ((.input | objects | .run_in_background | . == true or . == "true") // false), $r.ranByToolUseId, null]],
  ends: [select(.type == "user") | .message.content | arrays | .[] | objects | select(.type == "tool_result") | (.content | text) as $t
    | [.tool_use_id, .is_error == true, ($r.toolDenialKind != null or ($t | test("^\\s*The user doesn't want to (proceed|take this action)"))),
       ($t | test("^\\s*(<tool_use_error>)?\\s*(This call has not run|This code was not run|Blocked)")), ($t | masked),
       (($r.toolUseResult | objects | .backgroundTaskId != null or .isAsync == true) // false), null]],
  stopped: (.type == "user" and (.message.content | text | startswith("[Request interrupted by user"))),
  owner: (($sub | not) and (.entrypoint // "cli") == "cli" and ((.type == "user" and ((.origin.kind? // "human") == "human") and .isMeta != true and .isCompactSummary != true
    and ([.message.content | arrays | .[] | select(.type? == "tool_result")] == [])) or (.attachment.type? == "queued_command" and .attachment.origin.kind? == "human")))}]"""
COPILOT = SHARED + r""".data as $d | [input_filename, input_line_number, .timestamp, {uuid: .id, agent: .agentId,
  calls: [select(.type == "tool.execution_start") | [$d.toolCallId, $d.toolName, (($d.arguments | objects | .command) // null),
    (($d.arguments | objects | .mode == "async" or .mode == "background" or .detach == true) // false), null, null]],
  ends: [select(.type == "tool.execution_complete") | [$d.toolCallId, ($d.success == false or ($d.shellExecution.exitCode // 0) != 0), false, false, ($d.result.content? // "" | masked), false, null]],
  stopped: (.type == "abort"), owner: (.type == "user.message" and $d.source == null and .agentId == null)}]"""
CODEX = SHARED + r""".payload as $p | ($p.type? == "item_completed" and $p.item.type == "CommandExecution") as $ran | [input_filename, input_line_number, .timestamp, {uuid: null,
  head: ((select(.type == "session_meta") | [$p.id, $p.parent_thread_id]) // null),
  calls: [if $ran then [$p.item.id, "command", $p.item.command[-1], false, null, $p.started_at_ms]
    elif $p.type? == "function_call" or $p.type? == "custom_tool_call" then [$p.call_id, $p.name, null, false, null, null] else empty end],
  ends: [if $ran then [$p.item.id, $p.item.status == "failed", $p.item.status == "declined", false, ($p.item.aggregated_output // "" | masked), false, $p.completed_at_ms]
    elif $p.type? == "custom_tool_call_output" or $p.type? == "function_call_output" then
      [$p.call_id, ($p.type == "custom_tool_call_output" and ($p.output | text | startswith("Script failed"))), false, false, false, false, null] else empty end],
  stopped: ($p.type? == "turn_aborted"), owner: ($p.type? == "item_completed" and $p.item.type == "UserMessage")}]"""
CODEX = CODEX.replace('select(.type? == "text")', "select(.text?)")
SOURCES = {"claude": (CLAUDE, [(".claude/projects", "*.jsonl")]), "copilot": (COPILOT, [(".copilot/session-state", "events.jsonl")]),
           "codex": (CODEX, [(".codex/sessions", "*.jsonl"), (".codex/archived_sessions", "*.jsonl")])}
TOOLS = {**dict.fromkeys(("AskUserQuestion", "ask_user", "request_user_input"), "owner"), **dict.fromkeys(("Agent", "Task", "task"), "agent"),
         **dict.fromkeys(("Poll", "TaskOutput", "BashOutput", "Monitor", "read_bash", "read_agent", "wait", "wait_agent"), "poll")}
SHELLS = ("Bash", "PowerShell", "bash", "powershell", "command")
BEFORE = {"do", "then", "else", "elif", "if", "while", "until", "!", "{", "time", "sudo", "nohup", "exec", "command", "env"}


class Call:
    def __init__(self, session, tool, begin, line, run, kind):
        self.session, self.tool, self.begin, self.end, self.line, self.run, self.kind = session, tool, begin, None, line, run, kind
        self.failed = self.ok = False


def seconds(at):
    return at / 1000 if isinstance(at, int) else datetime.datetime.fromisoformat(at).timestamp()


def simple(run):
    """The commands of a shell line as lists of words, by shlex and not by the product's own reading."""
    kept, end = [], None
    for line in run.replace("\\\n", " ").split("\n"):
        if end is None:
            kept.append(line)
            found = re.search(r"(?<!<)<<-?\s*[\"'\\]?(\w+)", line)
            end = found and found[1]
        elif line.strip() == end:
            end = None
    # shlex takes a sign such as the one in ${#name} for a comment.
    lexer = shlex.shlex(re.sub(r"(?<=[^\s;&|()])#", "_", "\n".join(kept)), posix=True, punctuation_chars=";&|()\n")
    lexer.whitespace, lexer.whitespace_split = " \t\r", True
    parts = [[]]
    try:
        for word in lexer:
            if word and set(word) <= set(";&|()\n"):
                parts.append([])
            else:
                parts[-1].append(word)
    except ValueError:
        pass  # what came before the open quote still counts
    return [part for part in parts if part]


def waits(run):
    """loop, sleep, poll or None for a shell line."""
    kinds, loop = set(), 0
    for words in simple(run):
        while words and (words[0] in BEFORE | {"for"} or re.match(r"\w+\+?=", words[0])):
            loop += words[0] in ("while", "until", "for")
            words = [] if words[0] == "for" else words[1:]
        if words[:1] == ["timeout"]:
            words = words[1:]
            while words and re.fullmatch(r"-.*|[\d.]+[smhd]?", words[0]):
                words = words[1:]
        if not words:
            continue
        name, rest = os.path.basename(words[0]), words[1:]
        if name in ("bash", "sh", "zsh") and len(rest) > 1 and re.fullmatch(r"-[a-z]*c", rest[0]):
            kinds.add(waits(rest[1]))
        elif name == "sleep":
            kinds.add("loop" if loop else "sleep")
        elif name == "done":
            loop = max(0, loop - 1)
        elif ("--watch" in rest or name == "gh" and "watch" in rest or name in ("ph", "kubectl", "docker") and rest[:1] == ["wait"]
              or name == "tail" and any(re.fullmatch(r"-[a-zA-Z0-9]*[fF]|--follow.*", word) for word in rest)):
            kinds.add("poll")
    return next((kind for kind in ("loop", "sleep", "poll") if kind in kinds), None)


def union(spans):
    total, reach = 0, 0
    for begin, end in sorted(spans):
        total += max(0, end - max(begin, reach))
        reach = max(reach, end)
    return total


def read(agent, lines, changed):
    """The flags of each line, the calls by id, the parents of sessions and the ids of scripts."""
    program, places = SOURCES[agent]
    files = collections.defaultdict(list)
    for file, *row in lines(program, "".join(changed(*place) for place in places)):
        files[file].append(row)
    flags, calls, parents, seen, scripts, names = {}, {}, {}, set(), set(), set()
    for file in sorted(files, key=lambda file: (seconds(files[file][0][1]), seconds(files[file][-1][1]), file)):
        path = pathlib.Path(file).relative_to(HOME)
        if agent == "codex" and path.name in names:
            continue  # archived, and still in its first place
        names.add(path.name)
        session = path.parts[2] if agent == "copilot" else path.stem.removeprefix("agent-")
        if agent == "claude" and "subagents" in path.parts:
            parents[session] = path.parts[3]
        head = next((row["head"] for _, _, row in files[file] if row.get("head")), None)
        if head:
            session, parents[head[0]] = head[0], head[1]
        for line, at, row in files[file]:
            flag = flags.setdefault((str(path), line), set())
            flag |= {name for name, there in (("stopped", row["stopped"]), ("corrected", row["owner"]), ("waiting", row["calls"])) if there}
            for _, failed, refused, not_run, masked, *_ in row["ends"]:
                flag |= {"refused"} if refused else set() if not_run else {"failed", "streak"} if failed else {"masked"} if masked else set()
            if row["uuid"] and row["uuid"] in seen:
                continue
            seen.add(row["uuid"])
            mine = row.get("agent") or session
            if mine != session:
                parents[mine] = session
            for name, tool, run, behind, script, begin in row["calls"]:
                shell = tool in SHELLS
                kind = None if behind else waits(run or "") if shell else TOOLS.get(tool)
                calls.setdefault((file, name) if agent == "copilot" else name, Call(mine, tool, seconds(begin or at), line, " ".join((run or "").split()) if shell else None, kind))
                scripts.add(script)
            for name, failed, refused, not_run, _, behind, end in row["ends"]:
                call = calls.get((file, name) if agent == "copilot" else name)
                if call and call.end is None:
                    call.end, call.failed = seconds(end or at), failed and not refused and not not_run
                    call.ok = not failed and not refused and (agent != "codex" or call.tool == "command")
                    call.kind = None if behind else call.kind
    return flags, calls, parents, scripts


def check(compare, lines, changed, inside, period):
    def ask(*args):
        done = start(HOME, *args, "--json", *period, tz=None)
        if done.returncode:
            raise SystemExit(f"friction {args[0]} failed")
        return json.loads(done.stdout)
    said = ask("groups")
    table, shown = said["rows"], ask("show", *(row["id"] for row in said["rows"]))["rows"]
    pointers = {(row["file"], row["line"]) for row in shown}
    compare("groups: the evidence is part of what show lists", all((one["file"], one["line"]) in pointers for row in table for one in row["evidence"]), True)
    compare("groups: show lists every event", len(shown), sum(row["events"] for row in table))
    compare("groups: failed signals, calls", sum(row["signals"].get("failed", 0) for row in table), sum(row["failed"] for row in ask("calls")["rows"]))
    rest = sum(note["count"] for note in said["notes"] if note["error"].startswith("output tokens"))
    compare("groups: tokens with those of no call and of calls without a signal, tokens", sum(row["tokens"] for row in table) + rest, sum(row["output"] for row in ask("tokens")["rows"]))
    hours = ask("waiting")["rows"]
    for agent in SOURCES:
        flags, calls, parents, scripts = read(agent, lines, changed)
        mine = [row for row in shown if row["file"].startswith("." + agent)]
        for signal in sorted({row["signal"] for row in mine}):
            here = [(row["file"], row["line"]) for row in mine if row["signal"] == signal]
            compare(f"{agent}: every pointer of {signal} is on a line with that flag, jq", all(signal in flags.get(place, ()) for place in here), True)
        ordered = sorted(calls.items(), key=lambda one: (one[1].begin, one[1].line))
        sessions, open_, streaks = collections.defaultdict(list), {}, 0
        for name, call in ordered:
            # Codex names no script for a command, so there every exec is taken for one.
            if not call.kind and name not in scripts and not (agent == "codex" and call.tool == "exec"):
                sessions[call.session].append(call)
            row = open_.setdefault((call.session, call.tool), [])
            if call.ok:
                row.clear()
            elif call.failed:
                row.append(call)
                streaks += len(row) == 3 and inside(int(row[0].begin * 1000))
        for row in sessions.values():
            same = []
            for call in [*row, None]:
                if same and call and call.run == same[0].run and not call.failed:
                    same.append(call)
                    continue
                if len(same) > 2:
                    for one in same:
                        one.kind = "status"
                same = [call] if call and call.run and not call.failed else []
        compare(f"{agent}: streaks, counted apart", sum(row["signal"] == "streak" for row in mine), streaks)

        def top(session):
            for _ in range(20):
                session = parents.get(session) or session
            return session
        kinds = collections.defaultdict(lambda: collections.defaultdict(list))
        for call in calls.values():
            if call.kind and inside(int(call.begin * 1000)):
                for kind in {call.kind, "all" if call.kind != "owner" else "owner"}:
                    kinds[kind][top(call.session)].append((call.begin, max(call.begin, call.end or call.begin)))
        ours = {row["kind"]: (row["calls"], round(row["hours"], 3)) for row in hours if row["agent"] == agent}
        for kind in sorted({*ours, *kinds}):
            compare(f"{agent}: waiting, {kind}, counted apart", ours.get(kind), (sum(map(len, kinds[kind].values())), round(sum(map(union, kinds[kind].values())) / 3600, 3)))
