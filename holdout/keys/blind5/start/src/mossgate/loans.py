"""Lending tools and taking them back."""


def add_tool(con, name, shelf):
    con.execute("INSERT INTO tools (name, shelf) VALUES (?, ?)", (name, shelf))
    con.commit()


def find_tool(con, name):
    return con.execute("SELECT * FROM tools WHERE lower(name) = lower(?)", (name,)).fetchone()


def lend(con, tool, member, day):
    if con.execute("SELECT 1 FROM loans WHERE tool_id = ? AND back_on IS NULL", (tool["id"],)).fetchone():
        raise ValueError(f"{tool['name']} is out at the moment")
    con.execute("INSERT INTO loans (tool_id, member_id, out_on) VALUES (?, ?, ?)",
                (tool["id"], member["id"], day.isoformat()))
    con.commit()


def bring_back(con, tool, day):
    con.execute("UPDATE loans SET back_on = ? WHERE tool_id = ? AND back_on IS NULL", (day.isoformat(), tool["id"]))
    con.commit()
