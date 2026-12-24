"""The rules: what a call works on, why it failed, what it waits for, which signals it gives, and when the owner corrects. Text comes in and does not stay."""
import collections
import os
import re
from typing import NamedTuple

SIGNALS = ("failed", "refused", "masked", "streak", "waiting", "stopped", "corrected")
SHELLS = {"Bash", "PowerShell", "bash", "powershell", "command"}
EDITS = {"Edit", "Write", "MultiEdit", "NotebookEdit", "edit", "create"}
READS = {"Read", "NotebookRead", "view"}
WAITS = {**dict.fromkeys(("AskUserQuestion", "ask_user", "request_user_input"), "owner"), **dict.fromkeys(("Agent", "Task", "task"), "agent"),
         **dict.fromkeys(("Poll", "TaskOutput", "BashOutput", "Monitor", "read_bash", "read_agent", "wait", "wait_agent"), "poll")}

# The first that matches is the cause. It names the symptom only.
CAUSES = [(name, re.compile(words, re.I | re.M)) for name, words in (
    ("bad call", r"inputvalidationerror|no such tool available|is not available: |unknown skill"),
    ("edit mismatch", r"string to replace not found|found \d+ matches of the string|has been modified since|has not been read yet|no changes to make|no match found|multiple matches found"),
    ("too large", r"exceeds maximum allowed|too large|maximum buffer|argument list too long"),
    ("timeout", r"timed? ?out\b|deadline exceeded|^exit code (?:124|143)\b"),
    ("syntax", r"syntax ?error|parse error|unexpected token|unmatched|bad substitution|unrecognized (?:option|argument)|unknown (?:option|flag|command)|invalid option|^usage:"),
    ("permission", r"permission denied|operation not permitted|eacces|unauthorized|forbidden|not authenticated"),
    ("network", r"connection (?:refused|reset|error)|econnrefused|could not resolve|network is unreachable|no such host|too many requests|bad gateway|service unavailable"),
    ("not found", r"no such file|not found|does not exist|no matches found|enoent|cannot find|no module named|no rule to make"),
    ("check failed", r"assertionerror|\b\d+ (?:failed|failures?)\b|\bfail(?:ed)?\b|make: \*\*\*|error\[e\d+\]"),
    ("exception", r"traceback \(most recent call last\)|panicked at|^panic: |uncaught"))]
MASKED = re.compile(r"^(?:FAIL|--- FAIL|make: \*\*\*|panic: |Traceback \(most)", re.M)

LOOPS = {"while", "until", "for"}
KEYWORDS = {"do", "then", "else", "elif", "if", "!", "{"}
ENDS = {"done", "fi", "esac", "}", "in", "case", "select", "function"}
# They only start another program. The options here take a value.
STARTERS = {"sudo": "-u -g -h -p", "time": "", "timeout": "-s -k --signal --kill-after", "env": "-u -C", "nohup": "", "exec": "", "command": "", "nice": "-n", "caffeinate": "-t -w",
            "xargs": "-n -I -P -L -s -E -d -a", "bash": "-O -o", "sh": "-o", "zsh": "-o", "dash": "-o"}
HELPERS = set("cd echo sleep export set unset source . true false : pwd kill wait mkdir rm rmdir touch cp mv chmod printf test [ [[ read exit return local declare trap pushd popd date type which tee command".split())
ONLY_READ = set("cat ls head tail less grep egrep fgrep rg sed awk cut sort uniq wc find fd jq diff stat file tree".split())
# Programs whose second word says what they do. For any other the second word can be private.
SECOND = {**dict.fromkeys("gmake task pip pip3 bun cargo rustup brew systemctl launchctl bundle rails rake mix dotnet gradle gradlew mvn poetry ph tmux aws gcloud terraform podman".split(), ""),
          "git": "-C -c --git-dir --work-tree --namespace", "make": "-C -f -I -j -o -W --directory --file", "go": "-C", "docker": "-H -c -l --context --config --host --log-level",
          "kubectl": "-n -s --namespace --context --kubeconfig --cluster --user", "helm": "-n --namespace --kube-context --kubeconfig", "gh": "-R --repo", "npm": "-C -w --prefix --workspace",
          "pnpm": "-C -F --dir --filter", "yarn": "--cwd", "just": "-f -d --justfile --working-directory", "uv": "--directory --project --python"}
VALUED = {name: set(options.split()) for name, options in {**STARTERS, **SECOND}.items()}
PROGRAM, PLAIN = re.compile(r"[a-z0-9_][a-z0-9._+-]{0,39}"), re.compile(r"(?=.{1,30}$)[a-z]+(?:[-_][a-z]+)*")
ASSIGNMENT = re.compile(r"\w+(?:\[[^\]]*\])?\+?=")
DOCUMENT = re.compile(r"(?<!<)<<-?[ \t]*[\"'\\]?([A-Za-z_][\w-]*)")
# No two branches can take the same text, so a long line costs one pass. Quotes start anew in a $( ) that stands in quotes.
TOKEN = re.compile(r"\\\n|[^\S\n]+|#[^\n]*|(?P<redirect>&?>>?&?|\d*[<>]+&?)|(?P<cut>\n|&&|\|[|&]?|;+|&|[()])"
                   r"""|(?P<word>(?:\\.|'[^']*'?|"(?:[^"\\$`]|\\.|`[^`]*`?|\$\((?:[^()"]|"[^"]*"|\([^()]*\))*\)|\$)*"?|`[^`]*`?|[^\s;&|()<>'"`\\])+)""", re.S)

WORKTREE = re.compile(r"(.*?/[^/]+)/\.(?:github|claude)/worktrees(?:/[^/]+|/?$)")

STOP = "[Request interrupted by user"
TAG = re.compile(r"<(?!pasted_content)[a-z][\w-]*[ >]")
STARTS = re.compile(r"\W*(?:please )?(?:no(?! (?:problem|worries|need|rush)\b)|nope|not|stop|wait|hold on|hang on|wrong|don't|do not|undo|revert)\b", re.I)
HOLDS = re.compile(r"\b(?:i (?:said|meant|asked|told you)|you (?:didn't|did not|don't need|forgot|missed)|did you (?:even )?(?:run|try|test|check)|why did you|still (?:not|broken|wrong|fail\w*|doesn't|isn't)"
                   r"|please (?:don't|do not|stop|undo|revert)|that's (?:wrong|not (?:it|right|correct|what|how)|the (?:wrong|old|other)))\b", re.I)
NEW_WISH = re.compile(r"\b(?:scratch that|changed my mind|on second thoughts?|change of plans?|never ?mind)\b", re.I)


class Work(NamedTuple):
    """What a call does, as far as it may be shown."""
    kind: str
    target: str
    wait: str | None = None
    does: bool = False  # a shell command that does more than read
    same: int | None = None  # equal for equal shell commands


class Signal(NamedTuple):
    name: str
    call: tuple
    session: str
    main: str
    file: str
    line: int
    at: object


def root_of(folder):
    tree = WORKTREE.match(folder)
    return tree[1] if tree else folder.rstrip("/")


def project_of(folder):
    return (os.path.basename(root_of(folder)) or "/") if folder else None


def file_target(path, folder):
    if not folder or path.startswith("~"):
        return "outside"
    root, path = root_of(folder), os.path.normpath(os.path.join(folder, path))
    tree = WORKTREE.match(path)
    path = tree[1] + path[tree.end():] if tree else path
    return project_of(root) + path[len(root):] if path.startswith(root + "/") else "outside"


def work(tool, given, folder, background=False):
    """The Work of a call with this input."""
    given = given if isinstance(given, dict) else {}
    path, run = given.get("file_path") or given.get("notebook_path") or given.get("path"), given.get("command")
    if tool in SHELLS and isinstance(run, str):
        target, telling, wait, does = shell(run)
        wait = None if background else wait
        return Work("waiting" if wait and not telling else "shell", target if telling or not wait else wait, wait, does, hash(" ".join(run.split())))
    if tool in EDITS | READS and isinstance(path, str):
        return Work("edit" if tool in EDITS else "read", file_target(path, folder))
    wait = None if background else WAITS.get(tool)
    if wait:
        return Work("waiting", wait, wait)
    return Work("shell", "other") if tool in SHELLS else Work("tool", tool)


def shell(run):
    """(target, whether it tells what the work is, kind of waiting, whether it does more than read) of a shell command."""
    found, loops, waits, does = [], [], set(), False
    for name, words, piped in programs(run):
        if name in LOOPS:
            loops.append([len(found), False])
        elif name == "done" and loops:
            before, sleeps = loops.pop()
            found = found[:before] if sleeps else found  # what a sleep loop looks at is not its work
        elif name not in ENDS:
            if name == "sleep":
                waits.add("loop" if loops else "sleep")
                loops[:] = [[before, True] for before, _ in loops]
            elif polls(name, words):
                waits.add("poll")
            does = does or name not in HELPERS | ONLY_READ | {"git"}
            if not piped:
                found.append((2 if name not in HELPERS | ONLY_READ else 1 if name in ONLY_READ else 0, title(name, words)))
    wait = next((kind for kind in ("loop", "sleep", "poll") if kind in waits), None)
    best = max((rank for rank, _ in found), default=0)
    return next((target for rank, target in reversed(found) if rank == best), "other"), best == 2, wait, does


def polls(name, words):
    return ("--watch" in words or name == "gh" and "watch" in words or name in ("ph", "kubectl", "docker") and words[:1] == ["wait"]
            or name == "tail" and any(re.fullmatch(r"-\w*[fF]|--follow.*", word) for word in words))


def title(name, words):
    """The program, and its second word where that is safe to show."""
    if name not in HELPERS and not PROGRAM.fullmatch(name):
        return "other"
    if name in SECOND:
        at = after_options(words, 0, name)
        while at < len(words) and (ASSIGNMENT.match(words[at]) or words[at].isdigit()):
            at = after_options(words, at + 1, name)
        if at < len(words) and PLAIN.fullmatch(plain(words[at])):
            return f"{name} {plain(words[at])}"
    return name


def after_options(words, at, name):
    while at < len(words) and words[at].startswith("-") and words[at] != "-":
        at += 2 if words[at] in VALUED[name] else 1
    return at


def programs(run, depth=0):
    """Each program of a shell command: name, the words after it, whether it stands after a pipe. The words of a loop come as programs too."""
    for words, piped in parts(run):
        at = 0
        while at < len(words):
            word, at = plain(words[at]), at + 1
            if word in LOOPS:
                yield word, [], piped
                if word == "for":
                    break
                continue
            if word in KEYWORDS or ASSIGNMENT.match(words[at - 1]):
                continue
            name = "://" if "://" in word else os.path.basename(word)
            if re.fullmatch(r"python[\d.]*", name) and words[at:at + 1] == ["-m"] and at + 1 < len(words):
                at += 1  # the module is the program
                continue
            if name in STARTERS and at < len(words) and not (name == "command" and words[at] in ("-v", "-V")):
                begin, at = at, after_options(words, at, name)
                if name == "timeout" and at < len(words) and re.fullmatch(r"[\d.]+[smhd]?", words[at]):
                    at += 1
                if name.endswith("sh") and at < len(words) and depth < 5 and any(re.fullmatch(r"-[a-z]*c", option) for option in words[begin:at]):
                    for inner, rest, after in programs(plain(words[at]), depth + 1):
                        yield inner, rest, after or piped
                    break
                if at < len(words):
                    continue
            yield name, words[at:], piped
            break


def parts(run):
    """The simple commands as lists of words, each with whether it stands after a pipe. Documents, comments, redirects and what is in $( ) are left out."""
    words, piped, skip, depth = [], False, False, 0
    for token in TOKEN.finditer(without_documents(run)):
        kind, text = token.lastgroup, token[0]
        if depth:
            depth += (text == "(") - (text == ")")
        elif kind == "redirect":
            skip = True
        elif kind == "word":
            if not skip:
                words.append(text)
            skip = False
        elif text == "(" and (skip or words and words[-1][-1] in "$="):
            depth, skip = 1, False
        elif kind == "cut" and (words or text != "\n"):
            if words:
                yield words, piped
            words, skip, piped = [], False, piped if text in "()" else text in ("|", "|&")
    if words:
        yield words, piped


def without_documents(run):
    kept, end = [], None
    for line in run.split("\n"):
        if end:
            end = None if line.strip() == end else end
        else:
            kept.append(line)
            found = DOCUMENT.search(line)
            end = found and found[1]
    return "\n".join(kept)


def plain(word):
    """A word without its quotes."""
    return re.sub(r"\\(.)|['\"]", r"\1", word, flags=re.S)


def look(text, outcome):
    """(cause, masked) from the output of a call."""
    if outcome == "failed":
        return next((name for name, words in CAUSES if words.search(text[:4000])), None), False
    return None, outcome in ("ok", "unmarked") and bool(MASKED.search(text))


class Talk:
    """Follows one session line by line, to know which call the owner means."""

    def __init__(self):
        self.calls, self.turn, self.first, self.stopped = [], 0, True, False

    def stop(self):
        """The call that was stopped."""
        self.stopped = True
        return self.calls[-1][0] if self.calls else None

    def says(self, text, refused):
        """The call that this message of the owner corrects, or None. refused() tells whether a call was."""
        text = text.strip()
        if not text or TAG.match(text):
            return None
        head = text[:300].replace(chr(8217), "'")  # a curly apostrophe
        wrong = self.stopped or not self.first and len(text) <= 600 and (STARTS.match(head) or HOLDS.search(head)) and not NEW_WISH.search(head)
        turn, called = self.calls[self.turn:] or self.calls, None
        if wrong and turn:
            called = self.calls[-1][0]
            if not self.stopped and not refused(called):
                names = names_in(text)
                called = max(enumerate(turn), key=lambda one: (len(names & names_in(one[1][2])), {"edit": 2, "shell": 1}.get(one[1][1], 0), one[0]))[1][0]
        self.turn, self.first, self.stopped = len(self.calls), False, False
        return called


def names_in(text):
    return set(re.findall(r"[a-z0-9]{3,}", text.lower()))


def in_order(calls):
    """The calls of each session, in order of time."""
    table = collections.defaultdict(list)
    for call in sorted((call for call in calls if call.tool), key=lambda call: (call.start, call.line)):
        table[call.agent, call.session].append(call)
    return table.values()


def signals(calls):
    """The signals that a call gives by itself. Stops and corrections come from the readers."""
    def at_end(name, call):
        return Signal(name, call, call.session, call.main, call.end_file, call.end_line, call.end)
    for row in in_order(calls):
        failed = collections.defaultdict(list)
        for call in row:
            if call.outcome in ("failed", "refused"):
                yield at_end(call.outcome, call)
            if call.masked:
                yield at_end("masked", call)
            if call.wait:
                yield Signal("waiting", call, call.session, call.main, call.file, call.line, call.start)
            if call.outcome == "failed":
                failed[call.tool].append(call)
                if len(failed[call.tool]) == 3:
                    yield at_end("streak", failed[call.tool][0])
            elif call.outcome == "ok":
                failed[call.tool].clear()


def with_status(calls):
    """The calls, with those marked as waiting that ask for the same thing three times in a row."""
    scripts, status = {(call.agent, call.outer) for call in calls}, set()
    for row in in_order(calls):
        same = []
        for call in row:
            if call.wait or (call.agent, call.key) in scripts:
                continue
            if call.same is None or call.outcome == "failed" or same and same[0].same != call.same:
                same = []
            if call.same is not None and call.outcome != "failed":
                same.append(call)
            if len(same) > 2:
                status |= {id(one) for one in same[-3:]}
    return [call._replace(wait="status") if id(call) in status else call for call in calls]


def split(answers, calls):
    """Output tokens by call: those of an answer in equal parts, and the part of a script to the calls that it made."""
    made, share = collections.defaultdict(list), collections.Counter()
    for call in calls:
        if call.outer is not None:
            made[call.agent, call.outer].append(call.key)

    def give(agent, keys, tokens, depth=0):
        for number, key in enumerate(keys):
            part = tokens // len(keys) + (number < tokens % len(keys))
            if (agent, key) in made and depth < 9:
                give(agent, made[agent, key], part, depth + 1)
            else:
                share[agent, key] += part
    for answer in answers:
        give(answer.agent, answer.calls, answer.tokens[1])
    return share
