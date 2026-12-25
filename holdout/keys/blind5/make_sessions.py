"""Write home/ and repo/: the sessions of three agents in one small project, and what the project looks like after them.

start/ is the project before the first session. Every command of a session really runs in a copy of it, with a clock of
our own, so what a tool prints agrees with the files. Only waits, prompts and faults of other machines are written by hand.
"""
import datetime
import difflib
import hashlib
import json
import pathlib
import random
import re
import shutil
import socket
import subprocess
import sys
import time
import uuid

HERE = pathlib.Path(__file__).resolve().parent
sys.path[:0] = [str(HERE.parent.parent / "tests"), str(HERE)]
sys.dont_write_bytecode = True
import helper  # noqa: E402

NAME = "mossgate"
CWD = "/work/" + NAME
CLOCK = '''import datetime as d
import os

base, calls = float(os.environ.get("FAKE_NOW", "0")), [0]


class date(d.date):
    @classmethod
    def today(cls):
        return cls.fromtimestamp(base)


class datetime(d.datetime):
    @classmethod
    def now(cls, tz=None):
        calls[0] += 1
        return cls.fromtimestamp(base + 2 * calls[0], tz)


d.date, d.datetime = date, datetime
'''


def iso(at):
    return datetime.datetime.fromtimestamp(at, datetime.timezone.utc).strftime("%Y-%m-%dT%H:%M:%S.%f")[:-3] + "Z"


def epoch(text):
    return datetime.datetime.fromisoformat(text + "+00:00").timestamp()


def mark(*parts):
    return hashlib.sha256("|".join(map(str, parts)).encode()).hexdigest()


def number_of(*parts):
    return str(uuid.UUID(mark(*parts)[:32], version=4))


class World:
    """The project on disk, and the shell in it."""

    def __init__(self, folder):
        self.folder, self.root, self.server = folder, folder / NAME, None
        shutil.copytree(HERE / "start", self.root)
        subprocess.run([sys.executable, "-m", "venv", "--without-pip", str(folder / "venv")], check=True)
        next((folder / "venv").glob("lib/python*/site-packages")).joinpath("sitecustomize.py").write_text(CLOCK)
        (folder / "home").mkdir()
        self.owner("git init -q -b main . && git init -q --bare ../remote.git && git remote add origin ../remote.git", "2026-11-09T18:00")
        for at, what, paths in (("2026-11-09T18:10", "docs: say what the shed is", "README.md CLAUDE.md AGENTS.md .gitignore config.toml"),
                                ("2026-11-12T19:31", "loans: lend a tool and take it back", "src schema Makefile tools"),
                                ("2026-11-15T10:02", "tools: check the main paths", "tests"),
                                ("2026-11-20T17:45", "remind: run from cron", ".")):
            self.owner(f"git add {paths} && git commit -q -m '{what}'", at)
        self.owner("git push -q -u origin main && make setup && make demo", "2026-11-20T17:50")

    def env(self, at):
        who = {f"GIT_{role}_{key}": value for role in ("AUTHOR", "COMMITTER")
               for key, value in (("NAME", "keeper"), ("EMAIL", "keeper@mossgate.example"), ("DATE", f"{int(at)} +0000"))}
        return {"PATH": f"{self.folder}/venv/bin:/usr/bin:/bin", "HOME": str(self.folder / "home"), "TZ": "UTC", "LANG": "en_US.UTF-8",
                "FAKE_NOW": str(int(at)), "PYTHONDONTWRITEBYTECODE": "1", "GIT_CONFIG_NOSYSTEM": "1", "GIT_PAGER": "cat",
                "GIT_CEILING_DIRECTORIES": str(self.folder), **who}

    def run(self, command, at):
        done = subprocess.run(["/bin/sh", "-c", command], cwd=self.root, env=self.env(at), stdout=subprocess.PIPE,
                              stderr=subprocess.STDOUT, text=True, timeout=120)
        if "make labels" in command:
            for _ in range(100):
                if (self.root / "var/labels.log").read_text().endswith("labels\n"):
                    break
                time.sleep(0.1)
        text = done.stdout.replace(str(self.root), CWD).replace(str(self.folder / "venv/bin"), "/usr/bin")
        text = re.sub(r"/[^\s\"']*/lib/python3\.\d+/", "/usr/lib/python3.13/", text)
        text = text.replace("To ../remote.git", "To https://git.mossgate.example/shed/mossgate.git")
        # While the page has the database, every test waits a second for it.
        failed = re.search(r"FAILED \(errors=(\d+)\)", text)
        slow = 1.05 * int(failed[1]) if failed and self.server else 0.05
        text = re.sub(r"(Ran \d+ tests? in )[\d.]+s", lambda m: f"{m[1]}{slow + int(mark(command, at)[:4], 16) / 1e6:.3f}s", text)
        return done.returncode, text.rstrip("\n")

    def owner(self, command, at):
        code, text = self.run(command, epoch(at))
        if code:
            raise SystemExit(f"{command}: {text}")

    def open(self, at, log=None):
        assert not self.server, "a server is still open"
        place = open(self.root / log, "w") if log else subprocess.DEVNULL
        self.server = subprocess.Popen([str(self.folder / "venv/bin/python3"), "-m", NAME, "serve"], cwd=self.root,
                                       env={**self.env(at), "PYTHONPATH": "src"}, stdout=place, stderr=place)
        for _ in range(100):
            with socket.socket() as plug:
                if not plug.connect_ex(("127.0.0.1", 8047)):
                    return
            time.sleep(0.05)
        raise SystemExit("the server did not start")

    def close(self):
        if self.server:
            self.server.terminate()
            self.server.wait()
            self.server = None


class Talk:
    """One session. The children know how their agent writes it down."""

    strict = False

    def __init__(self, world, name, at):
        self.world, self.name, self.t, self.rows, self.seen = world, name, epoch(at), [], {}
        self.random, self.calls, self.first, self.context, self.total = random.Random(name), 0, True, 14000, [0, 0, 0, 0]
        self.id, self.children, self.asked = number_of(name), [], self.t
        self.begin()

    # What the stories use.

    def me(self, text, after=None):
        if not self.first:
            self.t += after if after is not None else self.random.uniform(50, 200)
        self.first = False
        self.asked = self.t
        self.person(text)

    def end(self, text):
        self.t += 3 + len(text) / 60
        self.spend(text)
        self.final(text)

    def sh(self, command, code=0, secs=None, say=None, fake=None, real=None, hold=0, **more):
        self.think()
        got, text = (code, fake) if fake is not None else self.world.run(real or command, self.t + hold + (secs or 0))
        if got != code:
            raise SystemExit(f"{self.name}: {command}: exit {got}, not {code}\n{text}")
        if secs is None:
            tests = re.search(r"Ran \d+ tests? in ([\d.]+)s", text)
            secs = float(tests[1]) + 0.4 if tests else self.random.uniform(0.05, 0.5)
        return self.call("shell", {"command": command, **more}, text, code, hold + secs, say)

    def read(self, path, first=None, last=None, say=None):
        self.think()
        text = (self.world.root / path).read_text()
        self.seen[path] = text
        lines = list(enumerate(text.splitlines(), 1))[(first or 1) - 1:last]
        return self.call("read", {"path": path, "first": first, "last": last}, lines, 0, 0.03, say)

    def grep(self, pattern, where, say=None, code=0):
        self.think()
        got, text = self.world.run(f"grep -rnE '{pattern}' {where}", self.t)
        assert got == code, (self.name, pattern, got, text)
        return self.call("grep", {"pattern": pattern, "path": where}, text, got, 0.06, say)

    def edit(self, path, old, new, say=None, stale=False):
        self.think(len(new) / 40)
        file = self.world.root / path
        text = file.read_text()
        changed = path in self.seen and self.seen[path] != text
        assert stale == (changed and self.strict), (self.name, path, "changed since it was read" if changed else "not changed")
        if stale:
            return self.call("edit", {"path": path, "old": old, "new": new, "before": text, "after": text}, "", 1, 0.02, say)
        assert text.count(old) == 1, (self.name, path, old, text.count(old))
        file.write_text(text.replace(old, new))
        self.seen[path] = file.read_text()
        return self.call("edit", {"path": path, "old": old, "new": new, "before": text, "after": self.seen[path]}, "", 0, 0.05, say)

    def create(self, path, text, say=None):
        self.think(len(text) / 40)
        file = self.world.root / path
        before = file.read_text() if file.exists() else None
        file.write_text(text)
        self.seen[path] = text
        return self.call("create", {"path": path, "before": before, "after": text}, "", 0, 0.05, say)

    # What they share.

    def think(self, more=0.0):
        self.t += self.random.uniform(5, 26) + more

    def number(self):
        self.calls += 1
        return mark(self.name, self.calls)

    def spend(self, text):
        out = 40 + len(str(text)) // 4
        use = (4, out, 300 + self.random.randrange(900), self.context)
        self.context += use[2] + out
        self.total = [a + b for a, b in zip(self.total, use)]
        self.use = use


class Claude(Talk):
    strict = True

    def begin(self):
        pass

    def person(self, text):
        self.rows.append(helper.typed(text, iso(self.t)))

    def interrupt(self, text, after):
        """The owner types while the agent works."""
        self.t += after
        self.rows.append(helper.queued(text, iso(self.t)))

    def prose(self, text, name, **more):
        self.rows.append(helper.record("assistant", [{"type": "text", "text": text}], iso(self.t), requestId="req_" + name[4:],
                                       message={"id": name, "model": "claude-opus-4-5", "usage": dict(zip(helper.FIELDS, self.use)), **more}))

    def final(self, text):
        self.prose(text, "msg_" + mark(self.name, "end", len(self.rows))[:22], stop_reason="end_turn")
        if not isinstance(self, Helper):
            self.rows.append({"type": "system", "subtype": "turn_duration", "durationMs": int((self.t - self.asked) * 1000), "timestamp": iso(self.t)})

    def ask(self, tool, given, say):
        number = self.number()
        name, call = "msg_" + number[:22], "toolu_" + number[22:44]
        self.spend(json.dumps(given) + (say or ""))
        if say:
            self.prose(say, name)
            self.t += 0.8
        self.rows.append(helper.answer(iso(self.t), self.use, [(call, tool, given)], name, message={"stop_reason": "tool_use"}))
        return call

    def call(self, key, given, out, code, secs, say):
        at = {"file_path": f"{CWD}/{given['path']}"} if "path" in given else {}
        denial, more = None, {}
        if key == "shell":
            tool, inputs = "Bash", {k: v for k, v in given.items() if k in ("command", "description", "timeout", "run_in_background")}
            text = out or "(Bash completed with no output)"
            if code and not given.get("plain"):
                text = f"Exit code {code}\n{out}".rstrip()
            denial = given.get("denial")
            more = {"toolUseResult": f"Error: {text}" if code else {"stdout": out, "stderr": "", "interrupted": False, "isImage": False}}
        elif key == "read":
            limits = {"offset": given["first"], "limit": given["last"] - given["first"] + 1} if given["first"] else {}
            tool, inputs, text = "Read", {**at, **limits}, "\n".join(f"{n:>6}{chr(8594)}{line}" for n, line in out)
        elif key == "grep":
            tool, inputs = "Grep", {"pattern": given["pattern"], "path": given["path"], "output_mode": "content", "-n": True}
            text, code = out or "No matches found", 0
        elif key == "edit":
            tool, inputs = "Edit", {**at, "old_string": given["old"], "new_string": given["new"], "replace_all": False}
            text = f"The file {at['file_path']} has been updated successfully."
            if code:
                text = ("<tool_use_error>File has been modified since read, either by the user or by a linter. "
                        "Read it again before attempting to write it.</tool_use_error>")
        else:
            tool, inputs, text = "Write", {**at, "content": given["after"]}, f"File created successfully at: {at['file_path']}"
        call = self.ask(tool, inputs, say)
        self.t += secs
        self.rows.append(helper.result(call, iso(self.t), text, bool(code), denial, **more))
        return out

    def refuse(self, command, after, say=None):
        """The owner says no to a command."""
        self.think()
        text = ("The user doesn't want to proceed with this tool use. The tool use was rejected (eg. if it was a file edit, the new_string was "
                "NOT written to the file). STOP what you are doing and wait for the user to tell you how to proceed.")
        self.call("shell", {"command": command, "denial": "user-rejected", "plain": True}, text, 1, after, say)

    def serve(self, say=None):
        self.think()
        self.world.open(self.t)
        self.call("shell", {"command": "make serve", "run_in_background": True},
                  f"Command running in background with ID: b{mark(self.name, self.calls)[:6]}", 0, 0.1, say)

    def stop(self, command, say=None):
        self.think()
        self.world.close()
        self.call("shell", {"command": command}, "", 0, 0.1, say)

    def sub(self, title, prompt, say=None):
        self.think()
        call = self.ask("Agent", {"description": title, "prompt": prompt, "subagent_type": "Explore"}, say)
        return Helper(self, call, title, prompt)

    def save(self, home):
        chain(self.rows, self.id, self.name)
        helper.save(home, f"-work-{NAME}/{self.id}.jsonl", self.rows)


class Helper(Claude):
    """A subagent. Its records are in a file of their own."""

    def __init__(self, parent, call, title, prompt):
        self.parent, self.back, self.title = parent, call, title
        super().__init__(parent.world, parent.name + " " + title, iso(parent.t)[:-1])
        self.short = "a" + mark(self.name)[:16]
        self.t = self.asked = parent.t + 0.5
        self.rows.append(helper.record("user", prompt, iso(self.t)))

    def done(self, text):
        self.end(text)
        up = self.parent
        up.t = self.t + 0.3
        up.rows.append(helper.result(self.back, iso(up.t), [{"type": "text", "text": text}],
                                     toolUseResult={"status": "completed", "agentId": self.short, "totalToolUseCount": self.calls,
                                                    "totalDurationMs": int((self.t - self.asked) * 1000)}))
        chain(self.rows, up.id, self.name, isSidechain=True, agentId=self.short)
        up.children.append(self)

    def save(self, home):
        path = f"-work-{NAME}/{self.parent.id}/subagents/agent-{self.short}"
        helper.save(home, path + ".jsonl", self.rows)
        helper.save(home, path + ".meta.json", [{"agentType": "Explore", "description": self.title, "toolUseId": self.back}])


def chain(rows, session, name, **more):
    """Give the records of Claude Code their place: session, folder, own id and the one before."""
    before = None
    for number, row in enumerate(rows):
        own = number_of(name, "row", number)
        row.update({"isSidechain": False, **more}, uuid=own, parentUuid=before, sessionId=session, cwd=CWD, gitBranch="main", version="2.1.0")
        before = own


class Copilot(Talk):
    def begin(self):
        self.rows.append(helper.opened(self.id, iso(self.t), CWD))
        self.rows[0]["data"].update(copilotVersion="0.0.390", producer="copilot-agent", startTime=iso(self.t))

    def person(self, text):
        self.rows.append(helper.event("user.message", iso(self.t), content=text, attachments=[]))

    def final(self, text):
        self.rows += [helper.event("assistant.message", iso(self.t), messageId=number_of(self.name, len(self.rows)), content=text, toolRequests=[]),
                      helper.used(iso(self.t), self.use)]

    def call(self, key, given, out, code, secs, say):
        call = "call_" + self.number()[:24]
        at = {"path": f"{CWD}/{given['path']}"} if "path" in given else {}
        if key == "shell":
            tool, inputs = "bash", {"command": given["command"], "description": given.get("description", "Run a command in the project")}
            text = f"{out}\n<exited with exit code {code}>".lstrip("\n")
        elif key == "read":
            limits = {"view_range": [given["first"], given["last"]]} if given["first"] else {}
            tool, inputs, text = "view", {**at, **limits}, "\n".join(f"{n}. {line}" for n, line in out)
        elif key == "grep":
            inputs = {"pattern": given["pattern"], "path": given["path"], "output_mode": "content", "-n": True}
            tool, text = "grep", out or "No matches found."
        elif key == "edit":
            tool, inputs, text = "edit", {**at, "old_str": given["old"], "new_str": given["new"]}, f"File {at['path']} updated with changes."
        else:
            tool, inputs, text = "create", {**at, "file_text": given["after"]}, f"Created file {at['path']} with {len(given['after'])} characters"
        self.spend(json.dumps(inputs) + (say or ""))
        self.rows += [helper.event("assistant.message", iso(self.t), messageId=number_of(call), content=say or "",
                                   toolRequests=[{"toolCallId": call, "name": tool, "arguments": inputs, "type": "function"}]),
                      helper.begun(call, iso(self.t + 0.1), tool, arguments=inputs)]
        self.t += secs + 0.1
        self.rows += [helper.ended(call, iso(self.t), True, code if key == "shell" else None, result={"content": text, "detailedContent": text}),
                      helper.used(iso(self.t), self.use)]
        return out

    def serve(self, say=None):
        self.think()
        self.world.open(self.t, "var/serve.log")
        self.call("shell", {"command": "(make serve > var/serve.log 2>&1 &); sleep 1", "description": "Start the page"}, "", 0, 1.1, say)

    def stop(self, command, say=None):
        self.think()
        self.world.close()
        self.call("shell", {"command": command, "description": "Stop the page"}, "", 0, 0.2, say)

    def save(self, home):
        self.rows.append(helper.closed(iso(self.t + 40), **{"gpt-5.1": self.total}))
        before = None
        for number, row in enumerate(self.rows):
            row.update(id=number_of(self.name, "row", number), parentId=before)
            before = row["id"]
        path = helper.save(home, f"{helper.COPILOT}{self.id}/events.jsonl", self.rows)
        path.with_name("workspace.yaml").write_text(f"id: {self.id}\ncwd: {CWD}\nbranch: main\ncreated_at: {self.rows[0]['timestamp']}\n")


class Codex(Talk):
    def begin(self):
        self.opened, self.turn = self.t, 0
        self.rows.append(helper.meta(self.id, iso(self.t), cwd=CWD))

    def message(self, role, text):
        kind = "input_text" if role == "user" else "output_text"
        return helper.entry("response_item", iso(self.t), type="message", role=role, content=[{"type": kind, "text": text}])

    def person(self, text):
        self.turn += 1
        turn = number_of(self.name, "turn", self.turn)
        self.rows += [helper.entry("event_msg", iso(self.t), type="task_started", turn_id=turn),
                      helper.entry("turn_context", iso(self.t), turn_id=turn, cwd=CWD, approval_policy="on-request", model="gpt-5.1-codex",
                                   sandbox_policy={"type": "workspace-write", "network_access": False}),
                      self.message("user", text), helper.entry("event_msg", iso(self.t), type="user_message", message=text)]

    def talk(self, text):
        self.rows += [helper.entry("event_msg", iso(self.t), type="agent_message", message=text), self.message("assistant", text)]

    def final(self, text):
        self.talk(text)
        self.rows += [helper.count(iso(self.t), self.use, self.total),
                      helper.entry("event_msg", iso(self.t), type="task_complete", turn_id=number_of(self.name, "turn", self.turn), last_agent_message=text)]

    def patch(self, call, given, secs):
        new = given["before"] is None
        lines = [*difflib.unified_diff((given["before"] or "").splitlines(), given["after"].splitlines(), lineterm="", n=2)][3 if new else 2:]
        lines = ["@@" if line.startswith("@@") else line for line in lines]
        patch = "\n".join(["*** Begin Patch", f"*** {'Add' if new else 'Update'} File: {given['path']}", *lines, "*** End Patch"])
        self.spend(patch)
        self.rows.append(helper.asked(call, iso(self.t), "apply_patch", input=patch))
        self.t += secs
        text = f"Exit code: 0\nWall time: 0.1 seconds\nOutput:\nSuccess. Updated the following files:\n{'A' if new else 'M'} {given['path']}\n"
        self.rows += [helper.told(call, iso(self.t), text), helper.count(iso(self.t), self.use, self.total)]

    def call(self, key, given, out, code, secs, say):
        call = "call_" + self.number()[:24]
        if say:
            self.talk(say)
            self.t += 0.7
        if key in ("edit", "create"):
            self.patch(call, given, secs)
            return out
        if key == "read":
            command = f"sed -n '{given['first'] or 1},{given['last'] or 220}p' {given['path']}"
            out = "\n".join(line for _, line in out)
        elif key == "grep":
            command = f"rg -n '{given['pattern']}' {given['path']}"
        else:
            command = given["command"]
        inputs = {"cmd": command, "workdir": CWD, **({"yield_time_ms": int(secs * 1000) + 10000} if secs > 10 else {})}
        self.spend(command)
        self.rows.append(helper.asked(call, iso(self.t), "exec_command", "function_call", arguments=json.dumps(inputs)))
        done = helper.command(call, iso(self.t), "failed" if code else "completed", code, out, 1, command)
        done["payload"]["completed_at_ms"] = done["payload"]["started_at_ms"] + int(secs * 1000)
        self.t += secs
        done["timestamp"] = iso(self.t)
        text = f"Chunk ID: {mark(call)[:6]}\nWall time: {secs:.4f} seconds\nProcess exited with code {code}\nOriginal token count: {len(out) // 4}\nOutput:\n{out}"
        self.t += 0.02
        self.rows += [done, helper.told(call, iso(self.t), text, "function_call_output"), helper.count(iso(self.t), self.use, self.total)]
        return out

    def save(self, home):
        day = datetime.datetime.fromtimestamp(self.opened, datetime.timezone.utc)
        helper.save(home, f".codex/sessions/{day:%Y/%m/%d}/rollout-{day:%Y-%m-%dT%H-%M-%S}-{self.id}.jsonl", self.rows)


def main():
    from stories import STORIES
    build = HERE / ".build"
    shutil.rmtree(build, ignore_errors=True)
    shutil.rmtree(HERE / "home", ignore_errors=True)
    build.mkdir()
    world = None
    kinds = {"claude": Claude, "copilot": Copilot, "codex": Codex}
    try:
        world = World(build)
        for number, (agent, at, story) in enumerate(STORIES, 1):
            talk = kinds[agent](world, f"{NAME}-{number:02}", at)
            story(talk, world)
            assert not world.server, f"session {number} leaves the server open"
            for one in (talk, *talk.children):
                one.save(HERE / "home")
            print(f"{number:>3} {agent:<8}{at} to {iso(talk.t)[:16]} calls {talk.calls:>3}"
                  + "".join(f" + {one.calls}" for one in talk.children) + f"  {talk.id}", flush=True)
        left = world.run("git status --short", 0)[1]
        assert not left, "not committed: " + left
        # The settings file of the project never changes in a session, so repo/.claude stays as it is.
        for path in (HERE / "repo").iterdir():
            if path.name != ".claude":
                shutil.rmtree(path) if path.is_dir() else path.unlink()
        for name in world.run("git ls-files", 0)[1].split():
            (HERE / "repo" / name).parent.mkdir(parents=True, exist_ok=True)
            shutil.copy(world.root / name, HERE / "repo" / name)
    finally:
        if world:
            world.close()
        shutil.rmtree(build)


if __name__ == "__main__":
    main()
