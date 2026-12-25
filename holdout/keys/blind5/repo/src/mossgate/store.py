"""The database file."""
import sqlite3

from mossgate import settings
from mossgate.tables import TABLES


# Columns that came later. They are added when the database is opened.
LATER = [
    ("loans", "due_on", "TEXT"),
    ("members", "phone", "TEXT"),
]


def connect(alone=False):
    path = settings.db_path()
    path.parent.mkdir(exist_ok=True)
    con = sqlite3.connect(path, timeout=1)
    con.row_factory = sqlite3.Row
    if alone:
        con.execute("PRAGMA locking_mode = EXCLUSIVE")
    for name, columns in TABLES.items():
        con.execute(f"CREATE TABLE IF NOT EXISTS {name} ({', '.join(columns)})")
    for table, column, kind in LATER:
        if column not in [row["name"] for row in con.execute(f"PRAGMA table_info({table})")]:
            con.execute(f"ALTER TABLE {table} ADD COLUMN {column} {kind}")
    con.commit()
    return con
