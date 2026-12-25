import support

from mossgate import loans, report


class Loans(support.Shed):
    def test_a_tool_goes_out_and_comes_back(self):
        loans.lend(self.con, self.rake, self.ada, support.DAY)
        self.assertEqual([row["tool"] for row in report.out(self.con)], ["Rake"])
        loans.bring_back(self.con, self.rake, self.later(2))
        self.assertEqual(report.out(self.con), [])

    def test_a_tool_goes_out_once(self):
        loans.lend(self.con, self.rake, self.ada, support.DAY)
        with self.assertRaises(ValueError):
            loans.lend(self.con, self.rake, self.ada, support.DAY)

    def test_a_tool_that_was_not_out(self):
        with self.assertRaisesRegex(ValueError, "The rake was not out."):
            loans.bring_back(self.con, self.rake, support.DAY)

    def test_a_loan_can_run_longer(self):
        loans.lend(self.con, self.rake, self.ada, support.DAY, days=30)
        self.assertEqual(report.out(self.con)[0]["due_on"], self.later(30).isoformat())

    def test_find_does_not_mind_capitals(self):
        self.assertEqual(loans.find_tool(self.con, "RAKE")["shelf"], "B2")
