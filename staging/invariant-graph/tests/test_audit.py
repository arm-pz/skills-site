"""Exercise the public runner against disposable Git histories."""
from concurrent.futures import ThreadPoolExecutor
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

RUNNER = Path(__file__).resolve().parents[1] / "scripts" / "audit.py"


class AuditTest(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        self.repo = self.root / "repo"
        self.repo.mkdir()
        self.history = self.root / "reports"
        self.git("init", "-q")
        self.git("config", "user.email", "fixture@example.invalid")
        self.git("config", "user.name", "Fixture")
        self.manifest = self.root / "rules.json"
        self.spec = dict(id="boundary", rule="No other import", paths=["tool.py"],
                         owner="tester", severity="medium",
                         check=dict(type="python-deny-import", modules=["other"]))
        self.policy(self.spec)

    def git(self, *args):
        return subprocess.check_output(["git", "-C", str(self.repo), *args], text=True).strip()

    def policy(self, spec):
        self.manifest.write_text(json.dumps({"invariants": [spec]}))

    def commit(self, content):
        (self.repo / "tool.py").write_text(content)
        self.git("add", "tool.py")
        self.git("commit", "-qm", "fixture")
        return self.git("rev-parse", "HEAD")

    def command(self, ref="HEAD"):
        return [sys.executable, str(RUNNER), "--repo", str(self.repo), "--ref", ref,
               "--manifest", str(self.manifest), "--history", str(self.history)]
    def audit(self, ref="HEAD"):
        card = json.loads(subprocess.check_output(self.command(ref), text=True))
        row = card["results"][0]
        if not row["gaps"]:
            self.assertTrue(self.saved(row).exists())
        return row

    def saved(self, row):
        return self.history / row["commit"] / row["checker"] / (row["signature"] + ".json")

    def test_selector_coverage_and_evidence_precedence(self):
        self.commit("import os\n")
        self.policy(dict(self.spec, paths=["tool.py", "missing.py"]))
        result = self.audit()
        self.assertEqual(result["verdict"], "UNKNOWN")
        self.assertIn("unmatched required selector: missing.py", result["gaps"])
        self.commit("import other\n")
        self.assertEqual(self.audit()["verdict"], "FAIL")

    def test_scalar_selector_rejected(self):
        self.commit("import os\n")
        self.policy(dict(self.spec, paths="*"))
        result = subprocess.run(self.command(), capture_output=True, text=True)
        self.assertNotEqual(result.returncode, 0)
        self.assertIn("expected a nonempty list", result.stderr)
        self.assertFalse(self.history.exists())

    def test_unrelated_rerun_preserves_historical_baseline(self):
        base = self.commit("import os\n")
        original = self.audit()
        self.policy(dict(self.spec, check=None))
        different = self.audit()
        self.assertEqual(different["verdict"], "UNKNOWN")
        self.assertNotEqual(self.saved(original), self.saved(different))
        self.assertTrue(self.saved(original).exists())
        self.assertFalse(self.saved(different).exists())
        bad = self.commit("import other\n")
        self.policy(self.spec)
        self.assertEqual(self.audit()["offending_commit"], bad)
        self.assertEqual(self.audit(base), original)

    def test_transient_timeout_then_healthy_rerun_at_same_sha(self):
        sha = self.commit("import os\n")
        wrapper = """
import runpy
import subprocess
import sys
from unittest.mock import patch
real = subprocess.run
def inject(args, **kwargs):
    if args[3] == "cat-file":
        raise subprocess.TimeoutExpired(args, timeout=30)
    return real(args, **kwargs)
sys.argv = sys.argv[1:]
with patch("subprocess.run", side_effect=inject):
    runpy.run_path(sys.argv[0], run_name="__main__")
"""
        normal = self.command()
        failed_read = subprocess.check_output(
            [normal[0], "-c", wrapper, *normal[1:]], text=True
        )
        attempt = json.loads(failed_read)["results"][0]
        self.assertEqual(attempt["verdict"], "UNKNOWN")
        self.assertIn("tool.py: TimeoutExpired", attempt["gaps"])
        self.assertFalse(self.saved(attempt).exists())
        recovered = self.audit()
        self.assertEqual(recovered["verdict"], "PASS")
        self.assertEqual(recovered["commit"], sha)
        self.assertEqual(self.saved(recovered), self.saved(attempt))
        bad = self.commit("import other\n")
        self.assertEqual(self.audit()["offending_commit"], bad)

    def test_parallel_identical_writes_and_conflict_no_overwrite(self):
        self.commit("import os\n")
        with ThreadPoolExecutor(max_workers=4) as executor:
            rows = list(executor.map(lambda _: self.audit(), range(4)))
        self.assertTrue(all(row == rows[0] for row in rows))
        path = self.saved(rows[0])
        self.assertEqual(list(path.parent.iterdir()), [path])
        old = path.read_bytes()
        altered = old.replace(b'"PASS"', b'"UNKNOWN"')
        self.assertNotEqual(old, altered)
        path.write_bytes(altered)
        rejected = subprocess.run(self.command(), capture_output=True, text=True)
        self.assertNotEqual(rejected.returncode, 0)
        self.assertIn("conflicting immutable observation", rejected.stderr)
        self.assertEqual(path.read_bytes(), altered)
        self.assertEqual(list(path.parent.iterdir()), [path])

    def test_complete_contiguous_regression(self):
        good = self.commit("import os\n")
        (self.repo / "tool.py").write_text("import other\n")
        self.assertEqual(self.audit(good)["verdict"], "PASS")  # ignores worktree
        bad = self.commit("from other.sub import item\n")
        first = self.audit()
        self.assertEqual(first["verdict"], "FAIL")
        self.assertEqual(first["offending_commit"], bad)
        self.assertEqual(first["evidence"][0]["line"], 1)
        self.commit("import os\nfrom other.sub import item\n")
        self.assertEqual(self.audit()["offending_commit"], bad)

    def test_missing_history_is_not_blame(self):
        self.commit("import os\n")
        self.audit()
        self.commit("import sys\n")
        current = self.commit("import other\n")
        result = self.audit()
        self.assertEqual(result["verdict"], "FAIL")
        self.assertIsNone(result["offending_commit"])
        self.assertEqual(result["earliest_observed_fail"], current)

    def test_unknown_and_no_inference_across_rule_revisions(self):
        self.commit("import os\n")
        self.assertEqual(self.audit()["verdict"], "PASS")
        self.commit("import other\n")
        self.policy(dict(self.spec, rule="New rule revision"))
        self.assertIsNone(self.audit()["offending_commit"])
        self.policy(dict(self.spec, check=None))
        self.assertEqual(self.audit()["verdict"], "UNKNOWN")
        self.policy(dict(self.spec, paths=["missing.py"]))
        self.assertEqual(self.audit()["verdict"], "UNKNOWN")
        self.policy(self.spec)
        self.commit("def incomplete(\n")
        self.assertEqual(self.audit()["verdict"], "UNKNOWN")


if __name__ == "__main__":
    unittest.main()
