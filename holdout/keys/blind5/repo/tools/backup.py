"""Copy the database to var/ and keep the newest five copies."""
import datetime
import pathlib
import sqlite3
import sys

from mossgate import settings

KEEP = 5


def backup(source, folder, today):
    old, new = sqlite3.connect(source), sqlite3.connect(folder / f"backup-{today}.db")
    old.backup(new)
    old.close()
    new.close()
    for path in sorted(folder.glob("backup-*.db"))[:-KEEP]:
        path.unlink()


if __name__ == "__main__":
    folder = pathlib.Path(sys.argv[1]) if len(sys.argv) > 1 else settings.db_path().parent
    backup(settings.db_path(), folder, datetime.date.today())
    print(f"backup: {len(list(folder.glob('backup-*.db')))} copies in {folder}")
