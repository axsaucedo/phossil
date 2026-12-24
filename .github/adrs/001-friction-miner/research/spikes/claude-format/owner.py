"""What is typed by the owner, what is injected, and how often he stops or corrects. Questions d and e."""
import re
from collections import Counter

from common import blocks, files, records, show, text_of, version_of

ORIGINS = set("human task-notification peer coordinator auto-continuation channel plugin observer none".split())
SOURCES = set("typed queued suggestion sdk system none".split())
TAGS = set("""command-name command-message command-args local-command-stdout local-command-stderr local-command-caveat
bash-input bash-stdout bash-stderr task-notification system-reminder ide_opened_file ide_selection
cross-session-message agent-message pasted_content teammate-message user-prompt-submit-hook""".split())
MODES = {"prompt", "task-notification", "bash", "none"}
STOP = "[Request interrupted by user"
RULES = {name: re.compile(rx, re.I) for name, rx in {
    "no": r"^(no|nope|nah)\b(?! (problem|worries|need|rush))",
    "stop or wait": r"^(stop|wait|hold on|hang on)\b",
    "wrong": r"^(that'?s |this is |it'?s )?(wrong|incorrect|not (right|correct|what|true))\b",
    "don't": r"^(please )?(don'?t|do not|never)\b",
    "undo": r"^(please )?(undo|revert|roll ?back)\b",
    "I said or meant": r"\bi (said|meant|asked (you|for)|told you|already (said|told))\b",
    "you did or did not": r"\b(you (didn'?t|did not|forgot|missed|ignored|should(n'?t| not) have|keep|still)|why (did|are|would) you)\b",
    "still broken": r"\bstill (not|doesn'?t|isn'?t|broken|fail\w*|wrong|the same)\b",
    "actually or instead": r"^actually\b|\binstead of\b",
}.items()}


def pick(value, allowed):
    value = "none" if value is None else value
    return value if value in allowed else "other"


def main():
    seen, versions = set(), set()
    shapes, queued, stops, facts, hits, structure, tags = (Counter() for _ in range(7))
    typed = 0
    for path, _, sub in files():
        first, after_stop, last_text, asked = True, False, "", False
        for rec in records(path):
            if rec.get("uuid") and rec["uuid"] in seen:
                continue
            seen.add(rec.get("uuid"))
            bs = blocks(rec)
            if rec.get("type") == "assistant" and not sub:
                words = "".join(b.get("text", "") for b in bs if b.get("type") == "text")
                last_text = words or last_text
                asked = asked or any(b.get("name") == "AskUserQuestion" for b in bs)
                continue
            att = rec.get("attachment")
            text = None
            if isinstance(att, dict) and att.get("type") == "queued_command":
                org = att.get("origin")
                org = pick(org.get("kind") if isinstance(org, dict) else None, ORIGINS)
                mode = pick(att.get("commandMode"), MODES)
                queued[f"{'subagent' if sub else 'main'} | mode {mode} | origin {org} | meta {bool(att.get('isMeta'))}"] += 1
                if sub or org != "human" or att.get("isMeta"):
                    continue
                text = text_of(att.get("prompt"))
                facts["owner messages in a queued_command attachment"] += 1
            elif rec.get("type") == "user":
                versions.add(version_of(rec))
                org = rec.get("origin")
                org = pick(org.get("kind") if isinstance(org, dict) else None, ORIGINS)
                body = "\n".join(b.get("text", "") for b in bs if b.get("type") == "text")
                has_result = any(b.get("type") == "tool_result" for b in bs)
                shape = ("tool result" if has_result else "compaction summary" if rec.get("isCompactSummary") else
                         "stop marker" if body.startswith(STOP) else "meta" if rec.get("isMeta") else "text")
                shapes[f"{'subagent' if sub else 'main'} | {shape} | origin {org} | source {pick(rec.get('promptSource'), SOURCES)} | {'headless' if rec.get('entrypoint') != 'cli' else 'cli'}"] += 1
                if shape == "stop marker":
                    stops[("for tool use" if "for tool use" in body[:60] else "plain") + (" | subagent" if sub else " | main") + (" | interruptedMessageId" if rec.get("interruptedMessageId") else " | no id")] += 1
                    after_stop = True
                    continue
                if shape != "text" or sub:
                    continue
                m = re.match(r"\s*<([a-z_-]+)", body)
                if m:
                    tags[f"origin {org} | tag {m.group(1) if m.group(1) in TAGS else 'other'}"] += 1
                if org != "human" or rec.get("entrypoint") != "cli":
                    continue
                if m and m.group(1) in TAGS - {"pasted_content"}:
                    facts["origin human but starts with a program tag (slash commands and the like)"] += 1
                    continue
                text = body
            if text is None:
                continue
            typed += 1
            text = text.strip().replace(chr(8217), "'")
            question = last_text.rstrip().endswith("?") or asked
            found = [name for name, rx in RULES.items() if rx.search(text[:300])]
            hits.update(found)
            if found:
                structure["hit at all"] += 1
                structure["false alarm: first message of the file"] += first
                structure["false alarm likely: agent had just asked"] += not first and question
                structure["false alarm likely: longer than 600 characters, a brief"] += len(text) > 600
                structure["supported: comes right after a stop"] += after_stop
                structure["left after those three filters"] += not first and len(text) <= 600 and not question
            facts["typed right after a stop"] += after_stop
            facts["typed, first message of the file"] += first
            facts["typed, longer than 600 characters"] += len(text) > 600
            first, after_stop, last_text, asked = False, False, "", False
    print("versions seen:", len(versions - {None}))
    show("user records", shapes)
    show("text records that start with a tag, main sessions", tags)
    show("queued_command attachments", queued)
    show("stop markers", stops)
    show("facts", facts)
    print("\ntyped by the owner:", typed)
    for name, k in hits.most_common():
        print(f"  {k:>5} {100 * k / typed:5.1f}%  {name}")
    show("correction hits by structure", structure)


if __name__ == "__main__":
    main()
