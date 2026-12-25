"""What every test starts from: one member and one rake."""
import datetime
import unittest

from mossgate import loans, members, store

DAY = datetime.date(2026, 1, 5)


class Shed(unittest.TestCase):
    def setUp(self):
        self.con = store.connect()
        self.addCleanup(self.con.close)
        for table in ("loans", "tools", "members"):
            self.con.execute(f"DELETE FROM {table}")
        self.con.commit()
        members.add(self.con, "Ada Quill", "ada@example.org")
        loans.add_tool(self.con, "Rake", "B2")
        self.ada = members.find(self.con, "Ada")
        self.rake = loans.find_tool(self.con, "rake")

    def later(self, days):
        return DAY + datetime.timedelta(days=days)
