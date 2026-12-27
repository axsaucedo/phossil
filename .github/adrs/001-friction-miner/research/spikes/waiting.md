# Spike 4: waiting, Claude Code part

Run on 2026-12-24 over real session files with [waiting.py](waiting/waiting.py). The counts and hours stay out of this page, since they come from real sessions. Copied records are dropped by `uuid`, oldest file first.

## What held

**Start and end.** Start is the `timestamp` of the record with the `tool_use` block. End is the one of its `tool_result`. Where the program also writes `durationMs`, the span is a little longer. The span includes time spent at a permission prompt.

**Hours.** Collect the spans of a session and all its subagents and take the union of the intervals.

The kinds: a sleep without a loop, a sleep in a loop, a wait tool (`Poll`, `TaskOutput` and the like), a waiting command (`ph wait`, `--watch`), an agent in the foreground, and a repeated status command.

The plain sum is well above the union, for waiting and for all calls. Rows of the union do not add up to the total, because kinds overlap. On one clock for the whole machine all calls take less still, since sessions run side by side.

**Sleeps are mostly sleep.** Most of the time in foreground sleeps without a loop was asked for by the sleep itself. The rest is other work in the same command.

**Subagents do most of it.** Main sessions alone wait for a small part of the hours.

**Parallel calls.** Some calls start while another call of the same file still runs.

**Background work.** A call can start in the background. Such a call itself returns at once. The end is in a later notice with the call id in `<tool-use-id>` and a `<status>`, found for most of them. The time from call to notice is not waiting, since the agent goes on, so it is reported apart.

## What broke

- **Repeated status commands cost calls, not hours.** Three or more equal commands in a row take almost no time. Report them as a count.
- **A loose rule finds more.** Many calls repeat a command three or more times somewhere in the file. Many may be real work, such as a test run again after an edit.
- **`REPL` returns at once** and its inner calls run on during `Poll`. The union handles it. The plain sum does not.
- **Sleeps inside `REPL` code are not seen**, only the `Poll` that waits for them.
- **Whether a minute of waiting was useful** is not in the data. A sleep for a build and a sleep for another agent look the same.

The kinds are our own rule. The times are recorded data. Codex and Copilot are not covered here.
