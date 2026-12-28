"""python -m unittest evals/test_feedback_gate.py   (from the skill folder)"""
import contextlib
import copy
import io
import json
import shutil
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
import feedback_gate as g  # noqa: E402

SOURCE = ROOT / "examples" / "first-try"


class Gate(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.dir = Path(self.tmp.name) / "work"
        shutil.copytree(SOURCE, self.dir)
        self.task = json.loads((self.dir / "task.json").read_text())
        self.lessons = [json.loads(x) for x in (self.dir / "lessons.jsonl").read_text().splitlines()]

    def run_gate(self, run=True):
        (self.dir / "task.json").write_text(json.dumps(self.task))
        (self.dir / "lessons.jsonl").write_text("\n".join(json.dumps(x) for x in self.lessons))
        out, err = io.StringIO(), io.StringIO()
        args = ["gate", str(self.dir / "task.json"), "--lessons", str(self.dir / "lessons.jsonl")]
        with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
            code = g.main(args + (["--run"] if run else []))
        return code, json.loads(out.getvalue()) if out.getvalue() else err.getvalue()

    def refuses(self, code, words):
        got, out = self.run_gate()
        self.assertEqual(got, code, out)
        self.assertIn(words, json.dumps(out) if isinstance(out, dict) else out)

    def test_example_is_ready(self):
        code, out = self.run_gate()
        self.assertEqual((code, out["problems"]), (g.READY, []))
        self.assertEqual(out["lessons_loaded"], ["first-try", "plain-first-minute"])
        self.assertIn("fresh-status (releases)", out["lessons_not_loaded"])

    def test_old_mistake_comes_back(self):
        # The live file regresses to the bug; the lesson from last time must stop it.
        shutil.copy(self.dir / "quiz_v1.py", self.dir / "quiz_v2.py")
        self.task["files"] = [{"path": "quiz_v2.py", "sha256": g.sha256(self.dir / "quiz_v2.py")}]
        self.refuses(g.HOLD, "lesson first-try: failed with exit 1")

    def test_commands_need_run(self):
        code, out = self.run_gate(run=False)
        self.assertEqual((code, out["ran"]), (g.HOLD, []))

    def test_check_that_cannot_see_the_mistake(self):
        self.lessons[0]["control"][-1] = "quiz_v2"
        self.refuses(g.HOLD, "does not prove it catches")

    def test_control_that_cannot_start(self):
        self.lessons[0]["control"] = ["no-such-program-here"]
        self.refuses(g.HOLD, "does not prove it catches")

    def test_changed_file(self):
        with open(self.dir / "quiz_v2.py", "a") as f:
            f.write("\n# edited after review\n")
        self.refuses(g.HOLD, "file changed since it was recorded")

    def test_check_that_edits_the_file(self):
        self.task["checks"].append({"id": "C2", "claim": "x", "check": [
            "{python}", "-c", "open('quiz_v2.py','a').write('#')"]})
        self.refuses(g.HOLD, "file changed while the checks ran")

    def test_new_files_need_a_new_review(self):
        self.task["files"].append({"path": "quiz_v1.py", "sha256": g.sha256(self.dir / "quiz_v1.py")})
        self.refuses(g.HOLD, "the review is not for this version")

    def test_missing_file(self):
        (self.dir / "quiz_v2.py").unlink()
        self.refuses(g.HOLD, "file missing")

    def test_self_review(self):
        self.task["review"]["reviewer"] = "  agent   a "
        self.refuses(g.HOLD, "the reviewer is the builder")

    def test_no_review(self):
        del self.task["review"]
        self.refuses(g.HOLD, "no reviewer")

    def test_disagreement(self):
        self.task["review"]["disagreements"] = ["the wording is confusing"]
        self.refuses(g.HOLD, "open disagreements")

    def test_judgement_needs_the_reviewer(self):
        del self.task["checks"][0]["reviewer"]
        self.refuses(g.HOLD, "C1: reviewer result is missing")

    def test_judgement_lesson_cannot_be_skipped(self):
        self.task["lesson_results"] = {}
        self.refuses(g.HOLD, "lesson plain-first-minute: builder result is missing")

    def test_result_without_evidence(self):
        self.task["checks"][0]["builder"]["evidence"] = " "
        self.refuses(g.HOLD, "gave no evidence")

    def test_result_for_an_old_version(self):
        self.task["checks"][0]["reviewer"]["revision"] = "old"
        self.refuses(g.HOLD, "result is for another version")

    def test_score_does_not_help(self):
        self.task["score"] = 10
        self.task["checks"][0]["reviewer"]["result"] = "unknown"
        self.refuses(g.HOLD, "reviewer result is unknown")

    def test_blocking_gap(self):
        del self.task["gaps"][0]["blocks"]
        self.refuses(g.STOP, "needs five volunteers")

    def test_last_round(self):
        self.task["round"] = 3
        self.assertEqual(self.run_gate()[0], g.READY)
        self.task["review"]["verdict"] = "fail"
        self.refuses(g.STOP, "round 3 of 3 used")

    def test_past_the_limit(self):
        self.task["round"] = 4
        self.refuses(g.STOP, "round 4 of 3 used")

    def test_scope_all_always_loads(self):
        self.lessons[2]["scope"] = "All"
        self.refuses(g.HOLD, "lesson fresh-status")

    def test_retired_lesson(self):
        self.lessons[1]["retired"] = "the owner, 2027-01-10: lesson moved"
        code, out = self.run_gate()
        self.assertEqual(code, g.READY)
        self.assertNotIn("plain-first-minute", out["lessons_loaded"])
        self.lessons[1]["retired"] = True
        self.refuses(g.BAD, "retired must say who")

    def test_timeout(self):
        self.assertEqual(g.execute(["{python}", "-c", "import time; time.sleep(5)"], self.dir, 1)[0], None)

    def test_bad_input(self):
        good = copy.deepcopy(self.task)
        for change in ({"checks": []}, {"scopes": []}, {"round": 0}, {"round": True}, {"files": "x"},
                       {"gaps": ["x"]}, {"builder": ""}, {"checks": [{"id": "a", "claim": "b", "check": "rm x"}]},
                       {"checks": [good["checks"][0], good["checks"][0]]}):
            self.task = dict(good, **change)
            self.assertEqual(self.run_gate()[0], g.BAD, change)
        self.task = good
        self.lessons.append(dict(self.lessons[0], id=" FIRST-TRY "))
        self.refuses(g.BAD, "duplicate lesson id")

    def test_load_prints_only_what_applies(self):
        out = io.StringIO()
        with contextlib.redirect_stdout(out):
            g.main(["load", str(self.dir / "lessons.jsonl"), "--scope", "releases"])
        self.assertEqual([x["id"] for x in json.loads(out.getvalue())], ["fresh-status"])


if __name__ == "__main__":
    unittest.main()
