"""Tests for scripts/spot_lines.py."""
import json
import os
import subprocess
import sys
import tempfile
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
SCRIPT = os.path.join(ROOT, "scripts", "spot_lines.py")
sys.path.insert(0, os.path.join(ROOT, "scripts"))

import spot_lines as sl  # noqa: E402

ANSWER = os.path.join(ROOT, "examples", "answer.txt")
NOTES = os.path.join(ROOT, "examples", "notes.txt")


def run(*args):
    return subprocess.run([sys.executable, SCRIPT, *args], capture_output=True, text=True)


class SplitTests(unittest.TestCase):
    def test_bullets_become_separate_claims(self):
        claims = sl.split_claims("- First thing happened.\n- Second thing happened.\n")
        self.assertEqual(claims, ["First thing happened.", "Second thing happened."])

    def test_numbered_bullets(self):
        claims = sl.split_claims("1. Alpha done.\n2) Beta done.")
        self.assertEqual(claims, ["Alpha done.", "Beta done."])

    def test_two_sentences_on_one_line(self):
        claims = sl.split_claims("The page went live. The team celebrated.")
        self.assertEqual(claims, ["The page went live.", "The team celebrated."])

    def test_decimal_is_not_split(self):
        claims = sl.split_claims("Sales rose 3.5 percent this week.")
        self.assertEqual(claims, ["Sales rose 3.5 percent this week."])

    def test_short_lead_in_skipped(self):
        claims = sl.split_claims("Here's your update:\n- One thing.")
        self.assertEqual(claims, ["One thing."])

    def test_blank_lines_ignored(self):
        self.assertEqual(sl.split_claims("\n\n  \n"), [])

    def test_notes_split_long_lines_into_sentences(self):
        notes = sl.split_notes("Tue: export bug fixed by Sam. Closed 9 support tickets.\nFri: sketching.")
        self.assertEqual(notes, ["Tue: export bug fixed by Sam.", "Closed 9 support tickets.", "Fri: sketching."])


class MatchTests(unittest.TestCase):
    def setUp(self):
        with open(ANSWER, encoding="utf-8") as f:
            self.answer = f.read()
        with open(NOTES, encoding="utf-8") as f:
            self.notes = f.read()
        self.report = sl.analyse(self.answer, self.notes)

    def claim(self, n):
        return self.report["claims"][n - 1]

    def test_example_has_seven_rough_claims(self):
        self.assertEqual(len(self.report["claims"]), 7)

    def test_supported_claim_finds_its_note(self):
        top = self.claim(1)["candidates"][0]
        self.assertEqual(top["note"], "Tue: export bug fixed by Sam.")

    def test_checkout_claim_finds_thursday_note(self):
        top = self.claim(3)["candidates"][0]
        self.assertEqual(top["note"], "Thu: new checkout page went live.")

    def test_wrong_number_gets_hint(self):
        item = self.claim(2)
        self.assertEqual(item["candidates"][0]["note"], "Closed 9 support tickets.")
        self.assertTrue(any("12" in h for h in item["hints"]))

    def test_number_word_gets_hint(self):
        item = self.claim(5)
        self.assertTrue(any("2" in h for h in item["hints"]))

    def test_matching_number_has_no_number_hint(self):
        notes = "Closed 9 support tickets."
        item = sl.analyse("We closed 9 support tickets.", notes)
        self.assertEqual(item["claims"][0]["hints"], [])

    def test_unrelated_claim_has_no_candidates(self):
        report = sl.analyse("The office cat won a prize.", self.notes)
        item = report["claims"][0]
        self.assertEqual(item["candidates"], [])
        self.assertTrue(item["hints"])

    def test_top_limits_candidates(self):
        report = sl.analyse(self.answer, self.notes, top=1)
        for item in report["claims"]:
            self.assertLessEqual(len(item["candidates"]), 1)

    def test_stopwords_do_not_create_matches(self):
        report = sl.analyse("It was that and this.", "It is this and that.")
        self.assertEqual(report["claims"][0]["candidates"], [])

    def test_report_never_marks_claims(self):
        for item in self.report["claims"]:
            self.assertNotIn("mark", item)
            self.assertNotIn("verdict", item)


class OutputTests(unittest.TestCase):
    def test_text_output_says_hint_not_verdict(self):
        r = run("--answer", ANSWER, "--notes", NOTES)
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertIn("HINT, NOT A VERDICT", r.stdout)
        self.assertIn("hint, not a verdict", r.stdout)

    def test_json_output(self):
        r = run("--answer", ANSWER, "--notes", NOTES, "--json")
        self.assertEqual(r.returncode, 0, r.stderr)
        data = json.loads(r.stdout)
        self.assertEqual(data["label"], "HINT, NOT A VERDICT")
        self.assertEqual(len(data["claims"]), 7)
        self.assertEqual(data["claims"][0]["claim_number"], 1)

    def test_missing_file_exits_2(self):
        r = run("--answer", "/nonexistent/answer.txt", "--notes", NOTES)
        self.assertEqual(r.returncode, 2)
        self.assertIn("Could not read input", r.stderr)

    def test_empty_notes_exits_2(self):
        with tempfile.NamedTemporaryFile("w", suffix=".txt", delete=False) as f:
            f.write("   \n")
            empty = f.name
        try:
            r = run("--answer", ANSWER, "--notes", empty)
            self.assertEqual(r.returncode, 2)
        finally:
            os.unlink(empty)

    def test_bad_top_exits_2(self):
        r = run("--answer", ANSWER, "--notes", NOTES, "--top", "0")
        self.assertEqual(r.returncode, 2)

    def test_missing_arguments_fail(self):
        r = run("--answer", ANSWER)
        self.assertNotEqual(r.returncode, 0)


if __name__ == "__main__":
    unittest.main()
