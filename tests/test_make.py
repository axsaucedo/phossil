"""What make deletes. It runs in a made-up folder with a copy of the Makefile, and never in this one."""
import shutil
import subprocess
import unittest

from helper import ROOT, home, source


class Clean(unittest.TestCase):
    @source("ours")
    def test_clean_leaves_what_make_did_not_write(self):
        with home() as folder:
            shutil.copy(ROOT / "Makefile", folder)
            ours, theirs = ("tmp/guide", "tmp/demo", "tmp/film", "tmp/all", "tmp/made-by-tests-1a2b3c4d", "viewer/target"), ("tmp/friction/report.md", "tmp/failing.py", "tmp/notes.md")
            for name in ours:
                (folder / name).mkdir(parents=True)
            for name in theirs:
                (folder / name).parent.mkdir(exist_ok=True)
                (folder / name).write_text("dear to someone\n")
            subprocess.run(["make", "clean"], cwd=folder, check=True, capture_output=True)
            self.assertEqual([name for name in ours if (folder / name).exists()], [])
            self.assertEqual([name for name in theirs if (folder / name).exists()], list(theirs))

    @source("ours")
    def test_a_folder_of_the_tests_is_named_as_clean_knows_it(self):
        with home() as folder:
            self.assertRegex(folder.name, "^made-by-tests-")


if __name__ == "__main__":
    unittest.main()
