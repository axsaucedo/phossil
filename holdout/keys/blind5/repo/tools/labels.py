"""Write sheets of shelf labels to var/."""
import datetime

from mossgate import settings, store

PER_SHEET = 4
DAYS = settings.load()["loan_days"]


def label(row):
    return f"<div class='label'><big>Shelf {row['shelf']}</big><br>{row['name']}<br><small>{DAYS} days</small></div>"


def say(text):
    print(f"{datetime.datetime.now():%H:%M:%S} {text}", flush=True)


con = store.connect()
rows = con.execute("SELECT name, shelf FROM tools ORDER BY substr(shelf, 1, 1), "
                   "CAST(substr(shelf, 2) AS INTEGER), name").fetchall()
con.close()
sheets = [rows[start:start + PER_SHEET] for start in range(0, len(rows), PER_SHEET)]
for number, sheet in enumerate(sheets, 1):
    (settings.ROOT / f"var/labels-{number}.html").write_text("\n".join(label(row) for row in sheet) + "\n")
    say(f"sheet {number}")
say(f"{len(sheets)} sheets, {len(rows)} labels")
