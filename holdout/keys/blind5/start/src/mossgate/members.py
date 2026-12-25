"""The people who may borrow."""


def add(con, name, mail):
    con.execute("INSERT INTO members (name, mail) VALUES (?, ?)", (name, mail))
    con.commit()


def find(con, text):
    return con.execute("SELECT * FROM members WHERE name LIKE ? ORDER BY name", (text + "%",)).fetchone()


def everyone(con):
    return con.execute("SELECT * FROM members ORDER BY name").fetchall()
