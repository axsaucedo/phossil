"""What is out, for the keeper."""
import datetime

from mossgate import loans

OUT = """SELECT tools.name AS tool, members.name AS member, members.mail, members.phone, loans.*
         FROM loans JOIN tools ON tools.id = tool_id JOIN members ON members.id = member_id
         WHERE back_on IS NULL ORDER BY out_on, tools.name"""


def out(con):
    return con.execute(OUT).fetchall()


def late(con, today):
    rows = []
    for row in out(con):
        days = (today - datetime.date.fromisoformat(loans.last_day(row))).days
        if days > 0:
            rows.append({"tool": row["tool"], "member": row["member"], "phone": row["phone"] or "", "days": days})
    return sorted(rows, key=lambda row: -row["days"])


def care(con):
    return con.execute("""SELECT tools.name AS tool, note FROM loans JOIN tools ON tools.id = tool_id
                          WHERE note IS NOT NULL ORDER BY tools.name""").fetchall()


def text(con, today):
    lines = ["Out now"]
    for row in out(con):
        lines.append(f"  {row['tool']:<14}{row['member']:<16}since {row['out_on']}")
    lines += ["", "Late"]
    for row in late(con, today):
        days = f"{row['days']} day{'s' * (row['days'] > 1)} late"
        lines.append(f"  {row['tool']:<14}{row['member']:<16}{days}  {row['phone']}".rstrip())
    lines += ["", "Needs a hand"]
    lines += [f"  {row['tool']:<14}{row['note']}" for row in care(con)]
    return "\n".join(lines)
