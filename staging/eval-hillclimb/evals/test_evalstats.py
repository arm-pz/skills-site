"""Run: python -m unittest evals/test_evalstats.py (from the skill folder). No network, no model."""
import json
import os
import random
import subprocess
import sys
import tempfile
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
SCRIPT = os.path.join(HERE, "..", "scripts", "evalstats.py")


def run(*args):
    p = subprocess.run([sys.executable, "-I", SCRIPT, *args], capture_output=True, text=True)
    return p.returncode, (json.loads(p.stdout) if p.stdout.strip() else None)


class EvalStats(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.dir = tmp.name
        self.cases = os.path.join(self.dir, "cases.jsonl")
        with open(self.cases, "w") as f:
            for i in range(40):
                f.write(json.dumps({"id": f"c{i:02d}"}) + "\n")
        code, self.split = run("split", self.cases, "--test-frac", "0.3", "--seed", "7")
        self.assertEqual(code, 0)
        self.split_path = os.path.join(self.dir, "split.json")
        with open(self.split_path, "w") as f:
            json.dump(self.split, f)

    def results(self, name, p_train, p_test, seed):
        rng = random.Random(seed)
        test = set(self.split["test"])
        path = os.path.join(self.dir, name)
        with open(path, "w") as f:
            for i in range(40):
                cid = f"c{i:02d}"
                p = p_test if cid in test else p_train
                for rep in (1, 2, 3):
                    f.write(json.dumps({"case": cid, "rep": rep, "score": 1.0 if rng.random() < p else 0.0}) + "\n")
        return path

    def test_split_is_stable_and_disjoint(self):
        _, again = run("split", self.cases, "--test-frac", "0.3", "--seed", "7")
        self.assertEqual(again["test"], self.split["test"])
        self.assertEqual(len(self.split["test"]), 12)
        self.assertFalse(set(self.split["train"]) & set(self.split["test"]))

    def test_compare_calls(self):
        base = self.results("base.jsonl", 0.5, 0.5, 1)
        expected = {
            "good": ((0.95, 0.95), 0, "keep"),
            "overfit": ((0.95, 0.5), 10, "revert"),
            "worse": ((0.2, 0.2), 10, "revert"),
            "same": ((0.5, 0.5), 20, "flat"),
        }
        for seed, (name, ((pt, ps), code, decision)) in enumerate(expected.items(), 2):
            cand = self.results(f"{name}.jsonl", pt, ps, seed)
            got_code, out = run("compare", base, cand, "--split", self.split_path)
            self.assertEqual((got_code, out["decision"]), (code, decision), name)

    def test_summary_flags_plumbing_and_headroom(self):
        path = os.path.join(self.dir, "p.jsonl")
        with open(path, "w") as f:
            f.write('{"case":"x","rep":1,"score":1,"error":"timeout"}\n')
            f.write('{"case":"y","rep":1,"score":1,"stop_reason":"max_tokens"}\n')
        code, out = run("summary", path)
        self.assertEqual(code, 0)
        self.assertEqual(out["all"]["plumbing"], {"errors": 1, "truncated": 1})
        self.assertTrue(any(w.startswith("headroom") for w in out["all"]["warnings"]))

    def test_agree_catches_a_changing_grader(self):
        a = self.results("a.jsonl", 0.5, 0.5, 11)
        code, out = run("agree", a, a)
        self.assertTrue(out["ok"])
        b = self.results("b.jsonl", 0.5, 0.5, 12)
        code, out = run("agree", a, b)
        self.assertFalse(out["ok"])

    def test_errored_candidate_reverts(self):
        base = self.results("base.jsonl", 0.5, 0.5, 1)
        cand = self.results("cand.jsonl", 0.95, 0.95, 21)
        rows = [json.loads(l) for l in open(cand)]
        for r in rows:
            if int(r["case"][1:]) % 3 == 0:
                r["error"] = "timeout"
        with open(cand, "w") as f:
            f.writelines(json.dumps(r) + "\n" for r in rows)
        code, out = run("compare", base, cand, "--split", self.split_path)
        self.assertEqual((code, out["decision"]), (10, "revert"))
        with open(cand, "w") as f:
            f.writelines(json.dumps(dict(r, error="timeout")) + "\n" for r in rows)
        code, out = run("compare", base, cand, "--split", self.split_path)
        self.assertEqual((code, out["decision"]), (10, "revert"))

    def test_too_few_cases_is_not_a_win(self):
        split = os.path.join(self.dir, "tiny.json")
        with open(split, "w") as f:
            json.dump({"train": ["a"], "test": ["b"]}, f)
        base = os.path.join(self.dir, "tb.jsonl")
        cand = os.path.join(self.dir, "tc.jsonl")
        with open(base, "w") as f:
            f.write('{"case":"a","rep":1,"score":0.5}\n{"case":"b","rep":1,"score":0.5}\n')
        with open(cand, "w") as f:
            f.write('{"case":"a","rep":1,"score":0.51}\n{"case":"b","rep":1,"score":0.51}\n')
        code, out = run("compare", base, cand, "--split", split)
        self.assertEqual((code, out["decision"]), (10, "revert"))

    def test_split_rejects_bad_fraction(self):
        code, _ = run("split", self.cases, "--test-frac", "1.0")
        self.assertEqual(code, 1)

    def test_constant_judge_score_is_not_a_flip(self):
        path = os.path.join(self.dir, "c.jsonl")
        with open(path, "w") as f:
            f.write('{"case":"x","rep":1,"score":0.5}\n{"case":"x","rep":2,"score":0.5}\n')
        _, out = run("summary", path)
        self.assertEqual(out["all"]["cases_that_flip_between_reps"], 0)

    def test_null_score_is_a_json_error(self):
        path = os.path.join(self.dir, "n.jsonl")
        with open(path, "w") as f:
            f.write('{"case":"x","rep":1,"score":null}\n')
        p = subprocess.run([sys.executable, "-I", SCRIPT, "summary", path], capture_output=True, text=True)
        self.assertEqual(p.returncode, 1)
        self.assertIn("error", json.loads(p.stderr))

    def test_missing_file_is_exit_1(self):
        code, _ = run("summary", os.path.join(self.dir, "nope.jsonl"))
        self.assertEqual(code, 1)


if __name__ == "__main__":
    unittest.main()
