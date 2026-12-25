"""Lending tools and taking them back."""
import datetime

from mossgate import settings


def add_tool(con, name, shelf):
    con.execute("INSERT INTO tools (name, shelf) VALUES (?, ?)", (name, shelf))
    con.commit()


def find_tool(con, name):
    return con.execute("SELECT * FROM tools WHERE lower(name) = lower(?)", (name,)).fetchone()


def lend(con, tool, member, day, days=None):
    due = day + datetime.timedelta(days=days or settings.load()["loan_days"])
    if con.execute("SELECT 1 FROM loans WHERE tool_id = ? AND back_on IS NULL", (tool["id"],)).fetchone():
        raise ValueError(f"The {tool['name'].lower()} is out at the moment.")
    con.execute("INSERT INTO loans (tool_id, member_id, out_on, due_on) VALUES (?, ?, ?, ?)",
                (tool["id"], member["id"], day.isoformat(), due.isoformat()))
    con.commit()


def last_day(row):
    if row["due_on"]:
        return row["due_on"]
    days = settings.load()["loan_days"]
    return (datetime.date.fromisoformat(row["out_on"]) + datetime.timedelta(days=days)).isoformat()


def bring_back(con, tool, day, note=None):
    done = con.execute("UPDATE loans SET back_on = ?, note = ? WHERE tool_id = ? AND back_on IS NULL",
                       (day.isoformat(), note, tool["id"]))
    con.commit()
    if not done.rowcount:
        raise ValueError(f"The {tool['name'].lower()} was not out.")


def fixed(con, tool):
    con.execute("UPDATE loans SET note = NULL WHERE tool_id = ?", (tool["id"],))
    con.commit()
