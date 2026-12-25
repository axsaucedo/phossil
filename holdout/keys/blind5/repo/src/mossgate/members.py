"""The people who may borrow."""


def add(con, name, mail, phone=""):
    con.execute("INSERT INTO members (name, mail, phone) VALUES (?, ?, ?)", (name, mail, phone))
    con.commit()


def find(con, text):
    return con.execute("SELECT * FROM members WHERE name LIKE ? ORDER BY name", (text + "%",)).fetchone()


def everyone(con):
    return con.execute("SELECT * FROM members ORDER BY name").fetchall()
