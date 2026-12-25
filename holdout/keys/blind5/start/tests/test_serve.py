import support

from mossgate import loans, serve


class Serve(support.Shed):
    def test_an_unknown_page(self):
        self.assertEqual(serve.page(self.con, "/nothing", support.DAY)[0], 404)

    def test_the_front_page_says_what_is_out(self):
        loans.lend(self.con, self.rake, self.ada, support.DAY)
        self.assertIn("Rake, shelf B2, out", serve.page(self.con, "/", self.later(1))[1])
