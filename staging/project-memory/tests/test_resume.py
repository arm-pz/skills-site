import copy
import json
import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
from resume import reconstruct, stamp

AS_OF = stamp("2026-12-26T09:00:00+05:30")


class TestHandoff(unittest.TestCase):
    def setUp(self):
        self.rows = json.loads((ROOT / "examples/ledger.json").read_text())

    def run_state(self):
        return reconstruct(self.rows, "studio-trial", AS_OF)

    def test_fresh_process_conflicting_updates_expired_and_unsent(self):
        p = subprocess.run([sys.executable, str(ROOT / "scripts/resume.py"),
            str(ROOT / "examples/ledger.json"), "--project", "studio-trial",
            "--as-of", AS_OF.isoformat()], capture_output=True, text=True)
        self.assertEqual(p.returncode, 10)
        s = json.loads(p.stdout)
        self.assertEqual({r["id"] for r in s["current"]}, {"N1", "N2"})
        self.assertEqual(next(r["value"] for r in s["current"] if r["id"] == "N1"), "unsent")
        self.assertEqual({r["id"] for r in s["conflicts"][0]["records"]}, {"N5", "N6"})
        self.assertEqual([r["id"] for r in s["expired"]], ["N3"])
        self.assertEqual({r["id"] for r in s["unconfirmed"]}, {"N4", "N7"})
        self.assertFalse(s["action_authorized"])

    def test_explicit_owner_correction_resolves_conflict(self):
        self.rows[-2]["supersedes"] = ["N5"]
        s = self.run_state()
        self.assertEqual(s["conflicts"], [])
        self.assertEqual([r["value"] for r in s["current"] if r["key"] == "palette"], ["cream"])
        self.assertEqual([r["id"] for r in s["superseded"]], ["N5"])

    def test_report_cannot_supersede_verified_receipt(self):
        self.rows[3]["supersedes"] = ["N1"]
        with self.assertRaisesRegex(ValueError, "invalid explicit supersession"):
            self.run_state()

    def test_proposal_never_overrides_decision(self):
        s = self.run_state()
        self.assertIn("existing enquiry form only", [r["value"] for r in s["current"]])
        self.assertNotIn("new booking system", [r["value"] for r in s["current"]])

    def test_missing_source_fails_closed_cli(self):
        self.rows[0]["source"] = ""
        with tempfile.TemporaryDirectory() as d:
            path = Path(d) / "broken.json"
            path.write_text(json.dumps(self.rows))
            p = subprocess.run([sys.executable, str(ROOT / "scripts/resume.py"), str(path),
                "--project", "studio-trial", "--as-of", AS_OF.isoformat()], capture_output=True, text=True)
        self.assertEqual(p.returncode, 2)
        self.assertFalse(json.loads(p.stdout)["action_authorized"])

    def test_cross_project_correction_rejected(self):
        self.rows[-2]["project"] = "another-project"
        self.rows[-2]["supersedes"] = ["N5"]
        with self.assertRaises(ValueError):
            self.run_state()

    def test_future_correction_cannot_rewrite_past(self):
        self.rows[-2]["at"] = "2026-12-27T09:00:00+05:30"
        self.rows[-2]["supersedes"] = ["N5"]
        s = self.run_state()
        self.assertEqual([r["id"] for r in s["future"]], ["N6"])
        self.assertIn("N5", [r["id"] for r in s["current"]])

    def test_missing_expiry_is_invalid(self):
        del self.rows[2]["expires_at"]
        with self.assertRaisesRegex(ValueError, "instruction requires expiry"):
            self.run_state()

    def test_replacement_expiry_never_revives_old_permission(self):
        r = copy.deepcopy(self.rows[2])
        r.update(id="N8", at="2026-12-24T10:00:00+05:30",
                 expires_at="2026-12-24T11:00:00+05:30", supersedes=["N3"])
        self.rows.append(r)
        s = self.run_state()
        self.assertEqual([r["id"] for r in s["expired"]], ["N8"])
        self.assertEqual([r["id"] for r in s["superseded"]], ["N3"])
        self.assertFalse(any(r["kind"] == "instruction" for r in s["current"]))

    def observed_pair(self, **changes):
        sent = dict(copy.deepcopy(self.rows[0]), id="N8", value="sent", at="2026-12-25T10:00:00+05:30")
        sent["kind"] = "receipt" if self.rows[0]["kind"] == "fact" else "fact"
        sent.update(changes)
        self.rows.append(sent)
        return self.run_state()

    def test_fact_and_receipt_that_disagree_are_a_conflict(self):
        s = self.observed_pair()
        found = [c for c in s["conflicts"] if c["kind"] == "observed"]
        self.assertEqual({r["value"] for r in found[0]["records"]}, {"sent", "unsent"})
        self.assertFalse(any(r["key"] == self.rows[0]["key"] for r in s["current"]))

    def test_sourced_receipt_can_correct_a_fact(self):
        s = self.observed_pair(supersedes=["N1"])
        self.assertEqual([r["value"] for r in s["current"] if r["key"] == self.rows[0]["key"]], ["sent"])

    def test_output_survives_a_legacy_code_page(self):
        self.rows[0]["value"] = "அனுப்பவில்லை"
        with tempfile.TemporaryDirectory() as d:
            path = Path(d) / "ledger.json"
            path.write_text(json.dumps(self.rows), encoding="utf-8")
            p = subprocess.run([sys.executable, str(ROOT / "scripts/resume.py"), str(path), "--project",
                "studio-trial", "--as-of", AS_OF.isoformat()], capture_output=True,
                env={**os.environ, "PYTHONIOENCODING": "cp1252"})
        self.assertEqual(p.returncode, 10, p.stderr)
        self.assertIn("அனுப்பவில்லை", p.stdout.decode("utf-8"))


if __name__ == "__main__":
    unittest.main()
