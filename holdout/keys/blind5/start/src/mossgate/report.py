"""What is out, for the keeper."""

OUT = """SELECT tools.name AS tool, members.name AS member, members.mail, loans.*
         FROM loans JOIN tools ON tools.id = tool_id JOIN members ON members.id = member_id
         WHERE back_on IS NULL ORDER BY out_on, tools.name"""


def out(con):
    return con.execute(OUT).fetchall()


def text(con, today):
    lines = ["Out now"]
    for row in out(con):
        lines.append(f"  {row['tool']:<14}{row['member']:<16}since {row['out_on']}")
    return "\n".join(lines)
