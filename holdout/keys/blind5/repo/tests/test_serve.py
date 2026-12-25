import support

from mossgate import loans, serve


class Serve(support.Shed):
    def test_an_unknown_page(self):
        self.assertEqual(serve.page(self.con, "/nothing", support.DAY)[0], 404)

    def test_find_a_tool(self):
        self.assertIn("Rake, shelf B2", serve.page(self.con, "/find?q=ra", support.DAY)[1])

    def test_find_nothing(self):
        self.assertIn("piano", serve.page(self.con, "/find?q=piano", support.DAY)[1])

    def test_the_front_page_says_what_is_out(self):
        loans.lend(self.con, self.rake, self.ada, support.DAY)
        self.assertIn("Rake, shelf B2, out", serve.page(self.con, "/", self.later(1))[1])

    def test_the_late_page(self):
        loans.lend(self.con, self.rake, self.ada, support.DAY)
        self.assertIn("Rake, Ada Quill, 3 days", serve.page(self.con, "/late", self.later(17))[1])
