import support

from mossgate import members


class Members(support.Shed):
    def test_find_by_the_first_letters(self):
        members.add(self.con, "Bo Thistle", "bo@example.org")
        self.assertEqual(members.find(self.con, "Bo")["mail"], "bo@example.org")

    def test_a_member_may_have_a_phone(self):
        members.add(self.con, "Bo Thistle", "bo@example.org", "0555 0101")
        self.assertEqual(members.find(self.con, "Bo")["phone"], "0555 0101")

    def test_everyone_is_sorted(self):
        members.add(self.con, "Aad Moss", "aad@example.org")
        self.assertEqual([row["name"] for row in members.everyone(self.con)], ["Aad Moss", "Ada Quill"])
