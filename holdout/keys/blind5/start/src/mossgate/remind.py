"""Reminders for tools that should be back."""
import datetime

from mossgate import report, settings


def due(con, today):
    limit = today - datetime.timedelta(days=settings.load()["loan_days"])
    return [row for row in report.out(con) if row["out_on"] < limit.isoformat()]


def message(row):
    return settings.text("reminder").format(tool=row["tool"], member=row["member"], since=row["out_on"])


def run(con, today, send=False):
    box = settings.ROOT / "var/outbox"
    messages = [(row, message(row)) for row in due(con, today)]
    for row, body in messages:
        if send:
            box.mkdir(parents=True, exist_ok=True)
            (box / f"{today}-{row['id']}.txt").write_text(f"To: {row['mail']}\n{body}")
        else:
            print(body)
    return len(messages)
