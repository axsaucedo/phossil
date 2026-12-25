"""The tables of the shed."""

TABLES = {
    "members": [
        "id INTEGER PRIMARY KEY",
        "name TEXT NOT NULL",
        "mail TEXT NOT NULL",
    ],
    "tools": [
        "id INTEGER PRIMARY KEY",
        "name TEXT NOT NULL",
        "shelf TEXT NOT NULL",
    ],
    "loans": [
        "id INTEGER PRIMARY KEY",
        "tool_id INTEGER NOT NULL",
        "member_id INTEGER NOT NULL",
        "out_on TEXT NOT NULL",
        "back_on TEXT",
        "note TEXT",
    ],
}
