import unittest

from mossgate import __main__, settings


class Deploy(unittest.TestCase):
    def test_the_crontab_uses_a_command_that_exists(self):
        lines = (settings.ROOT / "deploy/crontab.example").read_text().splitlines()
        words = [line.split("-m mossgate ")[1].split(" >>")[0].split() for line in lines if "-m mossgate " in line]
        self.assertEqual([__main__.options(one).command for one in words], ["remind"])
