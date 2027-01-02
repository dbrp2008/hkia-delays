import tempfile
import unittest
from datetime import date
from pathlib import Path

from app.keep_old_files import LIST, keep

TODAY = date(2027, 1, 20)


def build(folder, *names):
    """Stands in for a fresh build with these files."""
    for name in names:
        path = Path(folder, "_next", "static", name)
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(b"new " + name.encode())


def live(files):
    """Stands in for the live site: {path: contents}. Anything else is a 404."""
    def fetch(path):
        if path not in files:
            raise OSError("404")
        return files[path]
    return fetch


class KeepOldFilesTest(unittest.TestCase):
    def run_keep(self, new, files):
        with tempfile.TemporaryDirectory() as folder:
            build(folder, *new)
            kept = keep(Path(folder), live(files), TODAY)
            lines = Path(folder, LIST).read_text(encoding="utf-8").splitlines()
            there = {p.relative_to(folder).as_posix(): p.read_bytes()
                     for p in Path(folder, "_next").rglob("*") if p.is_file()}
        return kept, lines, there

    def test_the_first_time_there_is_nothing_to_keep(self):
        kept, lines, _ = self.run_keep(["a.css"], {})
        self.assertEqual((kept, lines), (0, ["_next/static/a.css"]))

    def test_replaced_files_are_kept_and_dated(self):
        files = {LIST: b"_next/static/old.css\n_next/static/same.js\n",
                 "_next/static/old.css": b"old", "_next/static/same.js": b"live"}
        kept, lines, there = self.run_keep(["new.css", "same.js"], files)
        self.assertEqual(kept, 1)
        self.assertEqual(there["_next/static/old.css"], b"old")
        self.assertEqual(there["_next/static/same.js"], b"new same.js")     # the new build's own copy
        self.assertEqual(lines, ["_next/static/new.css", "_next/static/same.js",
                                 "_next/static/old.css 2027-01-20"])

    def test_files_are_dropped_after_two_weeks(self):
        files = {LIST: b"_next/static/a.css 2027-01-06\n_next/static/b.css 2027-01-05\n",
                 "_next/static/a.css": b"a", "_next/static/b.css": b"b"}
        kept, lines, there = self.run_keep(["new.css"], files)
        self.assertEqual(kept, 1)
        self.assertIn("_next/static/a.css 2027-01-06", lines)              # replaced 14 days ago
        self.assertNotIn("_next/static/b.css", there)                      # 15 days

    def test_a_bad_or_missing_entry_is_skipped(self):
        files = {LIST: b"_next/static/gone.css\n../secret\n_next/static/../../x\nindex.html\n"
                       b"_next/static/c.css someday\n", "index.html": b"old page"}
        kept, lines, there = self.run_keep(["new.css"], files)
        self.assertEqual((kept, lines, list(there)), (0, ["_next/static/new.css"], ["_next/static/new.css"]))


if __name__ == "__main__":
    unittest.main()
