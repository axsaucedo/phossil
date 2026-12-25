import support

from mossgate import loans, remind


class Remind(support.Shed):
    def setUp(self):
        super().setUp()
        loans.lend(self.con, self.rake, self.ada, support.DAY)

    def test_nobody_is_reminded_early(self):
        self.assertEqual(remind.due(self.con, self.later(14)), [])

    def test_a_late_tool_is_reminded(self):
        self.assertEqual([row["tool"] for row in remind.due(self.con, self.later(15))], ["Rake"])

    def test_the_message_names_the_tool(self):
        body = remind.message(remind.due(self.con, self.later(15))[0], self.later(15))
        self.assertIn("Rake", body)
        self.assertIn("Ada Quill", body)
        self.assertIn("5 January", body)

    def test_the_second_one_is_another_text(self):
        row = remind.due(self.con, self.later(29))[0]
        self.assertEqual(remind.message(row, self.later(28)), remind.message(row, self.later(15)))
        self.assertNotEqual(remind.message(row, self.later(29)), remind.message(row, self.later(15)))
