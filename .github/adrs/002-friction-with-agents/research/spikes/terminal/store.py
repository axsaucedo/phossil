"""The index of the viewer: one DuckDB file, filled by the owner's extension agent_data. It holds what was said, every call, and of a long output the start and the end."""
import glob, os, time
import duckdb
AGENTS = {"claude": (".claude", "projects/**/*.jsonl"), "codex": (".codex", "sessions/**/rollout-*.jsonl"), "copilot": (".copilot", "session-state/*/events.jsonl")}
EDGE = 1500
SCHEMA = """
create table if not exists files(path varchar, size bigint, mtime double);
create table if not exists said(key varchar, sid varchar, line bigint, who varchar, ts double, words varchar);
create table if not exists calls(key varchar, sid varchar, agent varchar, helper boolean, project varchar, folder varchar, file varchar, line bigint, result_line bigint, tool varchar, what varchar, ts double, secs double, outcome varchar, refused_by varchar, wait varchar, size bigint, printed varchar);
create table if not exists used(key varchar, agent varchar, project varchar, model varchar, ts double, input bigint, output bigint, written bigint, cached bigint);
create table if not exists sessions(key varchar);
"""
# One key for a session in all tables: its file, and for Copilot, whose files all have one name, its folder.
KEY = "case when source='copilot' then session_id else {} end"
NAME = "regexp_extract({}, '[^/]+$')"
PROJECT = "regexp_extract(regexp_replace(project_path, '/\\.(github|claude)/worktrees/.*$', ''), '[^/]+$')"
EPOCH = "epoch({}::timestamptz) + " + str(time.localtime().tm_gmtoff)   # local time, so that days and hours are his
WHAT = "case when not json_valid({0}) then {0} else coalesce(json_extract_string({0}, '$.command'), json_extract_string({0}, '$.cmd'), json_extract_string({0}, '$.file_path'), json_extract_string({0}, '$.path'), json_extract_string({0}, '$.pattern'), json_extract_string({0}, '$.description'), {0}) end"
WAIT = """case when tool_name in ('AskUserQuestion','ask_user','request_user_input') then 'for you' when tool_name in ('Agent','Task','task') then 'for a helper'
 when tool_name in ('Poll','TaskOutput','BashOutput','Monitor','read_bash','read_agent','wait','wait_agent') then 'for a program'
 when regexp_matches(what, '(while|until|for)\\b.*\\bsleep\\b') then 'in a loop' when regexp_matches(what, '(^|[;&|]\\s*)sleep\\s+\\d') then 'asleep' when regexp_matches(what, 'gh run watch|--watch\\b|tail -\\w*f|ph wait') then 'for a program' end"""

class Store:
    def __init__(self, db, home, folders, extension, threads=4):
        self.con = duckdb.connect(db, config={"allow_unsigned_extensions": "true", "threads": threads, "memory_limit": "700MB"})
        self.con.execute(f"load '{extension}'"); self.con.execute("set enable_progress_bar=false; set preserve_insertion_order=false"); self.con.execute(SCHEMA)
        self.home, self.folders = home, ",".join(folders)

    def ask(self, sql, *values):
        return self.con.cursor().execute(sql, values).fetchall()

    def refresh(self):
        """Reads what is new or has grown. Gives the number of files read."""
        con, known = self.con, dict((p, (s, m)) for p, s, m in self.con.execute("select * from files").fetchall()); read = 0; gone = set(known); rows = []
        for agent, (root, pattern) in AGENTS.items():
            base = os.path.join(self.home, root); new = []
            for path in glob.glob(os.path.join(base, pattern), recursive=True):
                about = os.stat(path); gone.discard(path); rows.append((path, about.st_size, about.st_mtime))
                if known.get(path) != rows[-1][1:]: new.append(about.st_mtime)
            if not new: continue
            read += len(new); how = f"path='{base}', source='{agent}', folders='{self.folders}', changed_since={int(min(new))}"
            con.execute("begin")
            key = KEY.format(NAME.format("file_path"))
            con.execute(f"""create or replace temp table c as select {key} as key, session_id as sid, source as agent, is_agent as helper, {PROJECT} as project, project_path as folder, file_path as file, line_number as line, result_line, coalesce(tool_name,'permission') as tool_name, coalesce(left({WHAT.format('tool_input')}, 400), '') as what,
                {EPOCH.format('started_at')} as ts, epoch(ended_at::timestamptz) - epoch(started_at::timestamptz) as secs, outcome, refused_by, length(output) as size, case when length(output) > {2 * EDGE} then left(output, {EDGE}) || chr(10) || right(output, {EDGE}) else output end as printed from read_calls({how})""")
            con.execute(f"""create or replace temp table s as select {KEY.format('file_name')} as key, session_id as sid, line_number as line, case when message_role='assistant' then 'agent' when is_agent or message_content like '<%' then 'program' else 'person' end as who, {EPOCH.format('"timestamp"')} as ts, message_content as words
                from read_conversations({how}) where message_type in ('user','assistant') and trim(coalesce(message_content,'')) <> ''""")
            con.execute(f"create or replace temp table u as select {key} as key, source as agent, {PROJECT} as project, model, {EPOCH.format('\"timestamp\"')} as ts, input_tokens, output_tokens, cache_creation_tokens, cache_read_tokens from read_usage({how})")
            for table, fresh in (("calls", "c"), ("said", "s"), ("used", "u")): con.execute(f"delete from {table} where key in (select key from {fresh})")
            con.execute(f"insert into calls select key, sid, agent, helper, project, folder, file, line, result_line, tool_name, what, ts, secs, outcome, refused_by, {WAIT}, size, printed from c order by ts"); con.execute("insert into said select * from s order by ts"); con.execute("insert into used select * from u order by ts")
            con.execute("drop table c; drop table s; drop table u; commit")
        if gone:
            keys = [os.path.basename(os.path.dirname(p)) if p.endswith("/events.jsonl") else os.path.basename(p) for p in gone]
            for table in ("calls", "said", "used"): con.execute(f"delete from {table} where key in (select unnest(?))", [keys])
        if read or gone:
            con.execute("begin; delete from files"); con.executemany("insert into files values(?,?,?)", rows) if rows else None
            con.execute("""create or replace table sessions as
                with c as (select key, any_value(sid) sid, any_value(agent) agent, bool_or(helper) helper, any_value(project) project, any_value(folder) folder, any_value(file) file, min(ts) a, max(ts + coalesce(secs,0)) b, count(*) calls, count(*) filter (outcome='failed') failed, count(*) filter (outcome='refused') refused, coalesce(sum(secs) filter (wait is not null), 0) waited from calls group by key),
                s as (select key, any_value(sid) sid, min(ts) a, max(ts) b, count(*) filter (who='person') spoken, arg_min(left(words,300), line) filter (who<>'agent') title from said group by key),
                u as (select key, any_value(agent) agent, any_value(project) project, sum(output) output from used group by key)
                select key, coalesce(c.sid, s.sid) sid, coalesce(c.agent, u.agent, case when key like 'rollout-%' then 'codex' when key like '%.jsonl' then 'claude' else 'copilot' end) agent, coalesce(c.helper, key like 'agent-%') helper, coalesce(c.project, u.project, '') project, coalesce(c.folder,'') folder, c.file, coalesce(s.title,'') title, least(c.a, s.a) a, greatest(c.b, s.b) b, coalesce(calls,0) calls, coalesce(failed,0) failed, coalesce(refused,0) refused, coalesce(waited,0) waited, coalesce(spoken,0) spoken, coalesce(output,0) output
                from s full join c using (key) left join u using (key) order by b desc""")
            con.execute("commit")
        return read

    def sessions(self, helpers=False):
        return self.ask("select key, sid, agent, project, title, a, b, calls, failed, refused, waited, spoken, output, helper, folder from sessions where ? or not helper order by b desc", helpers)

    def edges(self, rows=15000):
        """Times that cut the calls into parts, newest first, so that a search can show the newest finds at once."""
        return [t for (t,) in self.ask(f"select ts from (select ts, row_number() over (order by ts desc) n from calls) where n % {rows} = 1 order by ts desc")]

    def find_said(self, words, most=200):
        return self.ask("select key, line, ts, who, words from said where contains(lower(words), lower(?)) order by ts desc limit ?", words, most)

    def find_calls(self, words, newest, oldest, most=200):
        return self.ask("select key, line, ts, tool, what, printed, contains(lower(what), lower(?)) from calls where ts <= ? and ts > ? and (contains(lower(printed), lower(?)) or contains(lower(what), lower(?))) order by ts desc limit ?", words, newest, oldest, words, words, most)

    def read(self, key):
        said = self.ask("select line, who, ts, words from said where key=?", key); calls = self.ask("select line, tool, what, ts, secs, outcome, refused_by, wait, size, result_line, file from calls where key=?", key)
        return sorted([(l, 0, w, t, x) for l, w, t, x in said] + [(c[0], 1, *c[1:]) for c in calls], key=lambda r: r[:2])

    def helpers(self, sid):
        return self.ask("select key, title, calls, failed, a from sessions where sid=? and helper order by a", sid)
