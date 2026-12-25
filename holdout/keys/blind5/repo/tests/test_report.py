import support

from mossgate import loans, report


class Report(support.Shed):
    def test_it_lists_what_is_out(self):
        loans.lend(self.con, self.rake, self.ada, support.DAY)
        self.assertIn("Rake          Ada Quill       since 2026-01-05", report.text(self.con, self.later(1)))

    def test_it_lists_what_needs_a_hand(self):
        loans.lend(self.con, self.rake, self.ada, support.DAY)
        loans.bring_back(self.con, self.rake, self.later(1), "handle loose")
        self.assertIn("Rake          handle loose", report.text(self.con, self.later(1)))
        loans.fixed(self.con, self.rake)
        self.assertEqual(report.care(self.con), [])

    def test_the_longest_is_on_top(self):
        loans.add_tool(self.con, "Axe", "B1")
        loans.lend(self.con, loans.find_tool(self.con, "Axe"), self.ada, support.DAY, days=30)
        loans.lend(self.con, self.rake, self.ada, self.later(1))
        self.assertEqual([row["tool"] for row in report.late(self.con, self.later(40))], ["Rake", "Axe"])

    def test_it_lists_what_is_late(self):
        loans.lend(self.con, self.rake, self.ada, support.DAY)
        self.assertEqual([row["tool"] for row in report.late(self.con, self.later(17))], ["Rake"])
        self.assertIn("Rake          Ada Quill       3 days late", report.text(self.con, self.later(17)))
        self.assertIn("1 day late", report.text(self.con, self.later(15)))
