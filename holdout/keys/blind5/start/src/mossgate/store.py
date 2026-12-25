"""The database file."""
import sqlite3

from mossgate import settings
from mossgate.tables import TABLES


def connect(alone=False):
    path = settings.db_path()
    path.parent.mkdir(exist_ok=True)
    con = sqlite3.connect(path, timeout=1)
    con.row_factory = sqlite3.Row
    if alone:
        con.execute("PRAGMA locking_mode = EXCLUSIVE")
    for name, columns in TABLES.items():
        con.execute(f"CREATE TABLE IF NOT EXISTS {name} ({', '.join(columns)})")
    con.commit()
    return con
