import support

from mossgate import loans, report


class Report(support.Shed):
    def test_it_lists_what_is_out(self):
        loans.lend(self.con, self.rake, self.ada, support.DAY)
        self.assertIn("Rake          Ada Quill       since 2026-01-05", report.text(self.con, self.later(1)))
