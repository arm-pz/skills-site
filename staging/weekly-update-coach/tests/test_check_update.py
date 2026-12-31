import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SCRIPT = ROOT / "scripts" / "check_update.py"
sys.path.insert(0, str(ROOT / "scripts"))
import check_update  # noqa: E402


def run(notes, draft, *extra):
    with tempfile.TemporaryDirectory() as d:
        n, f = Path(d) / "n.txt", Path(d) / "d.txt"
        n.write_text(notes, encoding="utf-8")
        f.write_text(draft, encoding="utf-8")
        p = subprocess.run([sys.executable, str(SCRIPT), "--notes", str(n), "--draft", str(f), *extra],
                           capture_output=True, text=True)
        return p.returncode, p.stdout, p.stderr


class CompareTests(unittest.TestCase):
    def test_good_example_passes(self):
        code, out, _ = run((ROOT / "examples/weekly-notes.txt").read_text(),
                           (ROOT / "examples/update-good.txt").read_text())
        self.assertEqual(code, 0)
        self.assertIn("PASS", out)

    def test_changed_example_fails_and_pairs(self):
        code, out, _ = run((ROOT / "examples/weekly-notes.txt").read_text(),
                           (ROOT / "examples/update-changed-numbers.txt").read_text())
        self.assertEqual(code, 1)
        self.assertIn("5 on draft line 5  (the notes have 3", out)
        self.assertIn("20 Dec on draft line 7  (the notes have 18 Dec", out)
        self.assertIn("FLAGGED", out)
        self.assertIn("15 on draft line 12", out)

    def test_changed_number(self):
        r = check_update.compare("closed 12 tickets", "Closed 15 tickets")
        self.assertEqual(r["verdict"], "FAIL")
        self.assertEqual(r["not_in_notes"][0]["maybe_changed_from"], "12")

    def test_added_number(self):
        r = check_update.compare("met the team", "Met the team, 4 people")
        self.assertEqual(r["verdict"], "FAIL")
        self.assertNotIn("maybe_changed_from", r["not_in_notes"][0])

    def test_vanished_number_is_listed_but_passes(self):
        r = check_update.compare("wrote 12 articles, 2 tickets open", "Wrote 12 articles")
        self.assertEqual(r["verdict"], "PASS")
        self.assertEqual([i["written"] for i in r["left_out"]], ["2"])

    def test_thousands_separator_matches(self):
        self.assertEqual(check_update.compare("1,200 signups", "1200 signups")["verdict"], "PASS")

    def test_percent_matches_plain(self):
        self.assertEqual(check_update.compare("up 40%", "up 40")["verdict"], "PASS")

    def test_decimal_trailing_zero(self):
        self.assertEqual(check_update.compare("3.50 hours", "3.5 hours")["verdict"], "PASS")

    def test_date_forms_match(self):
        for notes, draft in [("due 12 Dec", "Due Dec 12"), ("due 12 December", "due 12/12"),
                             ("due 2026-12-12", "due 12th Dec"), ("due Dec 12, 2026", "due 12 Dec")]:
            with self.subTest(notes=notes, draft=draft):
                self.assertEqual(check_update.compare(notes, draft)["verdict"], "PASS")

    def test_changed_date_fails(self):
        r = check_update.compare("due 18 Dec", "due 19 Dec")
        self.assertEqual(r["verdict"], "FAIL")
        self.assertEqual(r["not_in_notes"][0]["maybe_changed_from"], "18 Dec")

    def test_time_counts_as_number(self):
        self.assertEqual(check_update.compare("call at 3pm", "Call at 4pm")["verdict"], "FAIL")
        self.assertEqual(check_update.compare("call at 3pm", "Call at 3pm")["verdict"], "PASS")

    def test_list_markers_ignored(self):
        self.assertEqual(check_update.compare("did stuff", "1. Did stuff\n2. More stuff")["verdict"], "PASS")

    def test_flagged_number_does_not_fail(self):
        r = check_update.compare("met client", "Met client, 6 people [not in your notes — check]")
        self.assertEqual(r["verdict"], "PASS")
        self.assertEqual(len(r["flagged"]), 1)

    def test_unflagged_same_number_fails(self):
        r = check_update.compare("met client", "Met client, 6 people")
        self.assertEqual(r["verdict"], "FAIL")

    def test_json_output(self):
        code, out, _ = run("closed 12", "closed 13", "--json")
        self.assertEqual(code, 1)
        self.assertEqual(json.loads(out)["verdict"], "FAIL")

    def test_empty_notes_is_bad_input(self):
        code, _, err = run("   \n", "closed 3")
        self.assertEqual(code, 2)
        self.assertIn("empty", err)

    def test_missing_file_is_bad_input(self):
        p = subprocess.run([sys.executable, str(SCRIPT), "--notes", "/nope/notes.txt", "--draft", "/nope/draft.txt"],
                           capture_output=True, text=True)
        self.assertEqual(p.returncode, 2)


if __name__ == "__main__":
    unittest.main()
