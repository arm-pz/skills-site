import io
import json
import os
import sys
import tempfile
import unittest
from contextlib import redirect_stdout, redirect_stderr

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
sys.path.insert(0, os.path.join(ROOT, "scripts"))
import check_five_lines as c  # noqa: E402

FENCE = chr(96) * 3

GOOD = """Job: Write a short email about our sale.
Material: The sale notes I paste below.
Reader: Our regular customers.
Shape: Under 100 words.
Don'ts: Don't add discounts that aren't in my notes.
"""


def run(args, stdin=""):
    out, err = io.StringIO(), io.StringIO()
    old = sys.stdin
    sys.stdin = io.StringIO(stdin)
    try:
        with redirect_stdout(out), redirect_stderr(err):
            code = c.main(args)
    finally:
        sys.stdin = old
    return code, out.getvalue(), err.getvalue()


class CheckTests(unittest.TestCase):
    def test_good_prompt_passes(self):
        r = c.check(GOOD)
        self.assertTrue(r["ok"], r)
        self.assertEqual(r["lines"]["Shape"], "Under 100 words.")

    def test_missing_line_fails(self):
        r = c.check(GOOD.replace("Reader: Our regular customers.\n", ""))
        self.assertFalse(r["ok"])
        self.assertIn("missing line: Reader", r["problems"])

    def test_shape_without_number_fails(self):
        r = c.check(GOOD.replace("Under 100 words.", "Short."))
        self.assertFalse(r["ok"])
        self.assertTrue(any("Shape has no number" in p for p in r["problems"]))

    def test_number_word_counts(self):
        r = c.check(GOOD.replace("Under 100 words.", "Three bullet points."))
        self.assertTrue(r["ok"], r)

    def test_fill_in_on_shape_is_allowed_with_note(self):
        r = c.check(GOOD.replace("Under 100 words.", "[fill in: a number, e.g. under 100 words]"))
        self.assertTrue(r["ok"], r)
        self.assertTrue(any("Shape still says" in n for n in r["notes"]))

    def test_fill_in_elsewhere_is_a_note_not_a_failure(self):
        r = c.check(GOOD.replace("Don't add discounts that aren't in my notes.", "[fill in]"))
        self.assertTrue(r["ok"], r)
        self.assertIn("Don'ts still says [fill in]", r["notes"])

    def test_empty_line_fails(self):
        r = c.check(GOOD.replace("Our regular customers.", ""))
        self.assertFalse(r["ok"])
        self.assertIn("empty line: Reader", r["problems"])

    def test_curly_apostrophe_and_plain_donts(self):
        for label in ["Don\u2019ts", "Donts", "DON'TS"]:
            r = c.check(GOOD.replace("Don'ts", label))
            self.assertTrue(r["ok"], (label, r))

    def test_bullets_numbering_and_bold(self):
        text = """- **1. Job:** Write a list.
* Material: My notes.
**Reader**: My team.
4) Shape: 5 bullet points
- Don'ts: No jargon.
"""
        r = c.check(text)
        self.assertTrue(r["ok"], r)

    def test_label_inside_sentence_is_not_a_line(self):
        r = c.check("Please do the job: write an email.\n" + GOOD.replace("Job: Write a short email about our sale.\n", ""))
        self.assertFalse(r["ok"])
        self.assertIn("missing line: Job", r["problems"])

    def test_duplicate_label_notes(self):
        r = c.check(GOOD + "Reader: Someone else.\n")
        self.assertTrue(r["ok"])
        self.assertTrue(any("Reader appears 2 times" in n for n in r["notes"]))

    def test_cli_file_exit_codes(self):
        with tempfile.TemporaryDirectory() as d:
            good = os.path.join(d, "good.txt")
            bad = os.path.join(d, "bad.txt")
            with open(good, "w") as fh:
                fh.write(GOOD)
            with open(bad, "w") as fh:
                fh.write("Job: Write something.\n")
            self.assertEqual(run([good])[0], 0)
            self.assertEqual(run([bad])[0], 1)
            self.assertEqual(run([os.path.join(d, "nope.txt")])[0], 2)

    def test_cli_stdin_json(self):
        code, out, _ = run(["--json"], GOOD)
        self.assertEqual(code, 0)
        self.assertTrue(json.loads(out)["ok"])

    def test_example_prompt_passes(self):
        with open(os.path.join(ROOT, "examples", "sale-email-before-after.md"), encoding="utf-8") as fh:
            text = fh.read()
        block = text.split("## After")[1].split(FENCE)[1]
        r = c.check(block)
        self.assertTrue(r["ok"], r)


if __name__ == "__main__":
    unittest.main()
