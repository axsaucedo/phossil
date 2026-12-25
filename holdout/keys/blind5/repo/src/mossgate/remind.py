"""Reminders for tools that should be back."""
import datetime

from mossgate import loans, report, settings


def due(con, today):
    return [row for row in report.out(con) if loans.last_day(row) < today.isoformat()]


def message(row, today):
    long_ago = (today - datetime.timedelta(days=14)).isoformat()
    name = "reminder_again" if loans.last_day(row) < long_ago else "reminder"
    day = datetime.date.fromisoformat(row["out_on"])
    return settings.text(name).format(tool=row["tool"], member=row["member"], since=f"{day.day} {day:%B}")


def run(con, today, mail=False):
    box = settings.ROOT / "var/outbox"
    messages = [(row, message(row, today)) for row in due(con, today)]
    for row, body in messages:
        if mail:
            box.mkdir(parents=True, exist_ok=True)
            (box / f"{today}-{row['id']}.txt").write_text(f"To: {row['mail']}\n{body}")
        else:
            print(body)
    return len(messages)
