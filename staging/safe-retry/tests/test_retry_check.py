"""Break the safe example job one way at a time. Each break must be caught by the scenario built for it."""
import concurrent.futures
import json
import pathlib
import shutil
import sys
import tempfile
import unittest

ROOT = pathlib.Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
import retry_check as rc  # noqa: E402

EXAMPLE = ROOT / "examples" / "weekly-update"
SAFE = (EXAMPLE / "job_after.py").read_text(encoding="utf-8")

# name: (old text, new text, scenario, words the finding must contain)
BREAKS = {
    "forgets it already sent": ('if state == "accepted":\n        return None', 'if state == "accepted":\n        attempts, state = attempts, "new"', "clean_rerun", "duplicate"),
    "key has no date": ('"weekly-update/%s/%s" % (week, to)', '"weekly-update/%s" % to', "next_occurrence", "missing"),
    "resends without looking": ("found = find(url, key)", "found = None", "lost_ack", "blind resend"),
    "gives up after a timeout": ("if attempts >= MAX_ATTEMPTS:", "if True:", "never_accepted", "missing"),
    "keeps the ledger in memory": ('"ledger.db"', '":memory:"', "crash_after_send", "duplicate"),
    "trusts the first 'not found'": ("if time.time() - tried_at < SETTLE:", "if False:", "lookup_lag", "duplicate"),
    "reads a failed lookup as 'not sent'": ('return "outcome unknown and lookup failed"', "found = None", "lookup_down", "duplicate"),
    "never stops retrying": ("MAX_ATTEMPTS = 2 ", "MAX_ATTEMPTS = 99 ", "provider_down", "too many attempts"),
    "hides unfinished work": ("return 1 if problems else 0", "return 0", "provider_down", "silent"),
    "retries a refusal": ("if 400 <= e.code < 500", "if False and e.code", "blocked", "too many attempts"),
    "ignores the budget": ("if (reserved + 1) * COST_CENTS > cap:", "if False:", "spend_cap", "over budget"),
    "stops short of the budget": ("(reserved + 1) * COST_CENTS > cap", "(reserved + 2) * COST_CENTS > cap", "spend_cap", "under-spent"),
    "makes up a receipt": ('mark(key, "accepted", json.load(r)["id"])', 'mark(key, "accepted", "ok")', "clean_rerun", "false receipt"),
}


def try_job(source, scenario, **changes):
    folder = pathlib.Path(tempfile.mkdtemp())
    try:
        (folder / "job_after.py").write_text(source, encoding="utf-8")
        raw = json.loads((EXAMPLE / "after.json").read_text(encoding="utf-8"))
        raw.update(changes)
        (folder / "c.json").write_text(json.dumps(raw), encoding="utf-8")
        return rc.check(rc.load(folder / "c.json"), scenario)
    finally:
        shutil.rmtree(folder)


class Examples(unittest.TestCase):
    def test_safe_job_passes_everything(self):
        results = rc.run_all(rc.load(EXAMPLE / "after.json"))
        self.assertEqual([r for r in results if r["verdict"] != "PASS"], [])
        self.assertEqual(len(results), 11)

    def test_usual_job_looks_fine_until_something_goes_wrong(self):
        got = {r["scenario"]: r["verdict"] for r in rc.run_all(rc.load(EXAMPLE / "before.json"))}
        self.assertEqual({k for k, v in got.items() if v == "PASS"}, {"clean_rerun", "next_occurrence"})
        self.assertEqual(sum(v == "FAIL" for v in got.values()), 9)


class Breaks(unittest.TestCase):
    def test_each_break_is_caught_for_the_right_reason(self):
        def one(item):
            name, (old, new, scenario, words) = item
            assert SAFE.count(old) == 1, "stale test: " + name
            return name, words, try_job(SAFE.replace(old, new), scenario)

        with concurrent.futures.ThreadPoolExecutor(4) as pool:
            for name, words, r in pool.map(one, BREAKS.items()):
                with self.subTest(name):
                    self.assertEqual(r["verdict"], "FAIL", r)
                    self.assertIn(words, " ".join(r["detail"]), r)


class Overlap(unittest.TestCase):
    """The gap between reading and claiming is tiny, so widen it. Only the atomic claim should save the job."""

    WIDE = SAFE.replace("    refusal = claim(", "    time.sleep(0.4)\n    refusal = claim(")

    def test_atomic_claim_holds_in_a_wide_gap(self):
        self.assertNotEqual(self.WIDE, SAFE)
        r = try_job(self.WIDE, "overlap")
        self.assertEqual(r["verdict"], "PASS", r)

    def test_without_the_claim_both_runs_send(self):
        broken = self.WIDE.replace("if (row[0] if row else 0) != seen_attempts:", "if False:")
        self.assertNotEqual(broken, self.WIDE)
        r = try_job(broken, "overlap")
        self.assertIn("duplicate", " ".join(r["detail"]), r)


class IdempotencyKeys(unittest.TestCase):
    """A provider that dedupes on a key: resending the same key is safe, a new key per try is not."""

    def job(self, key):
        s = SAFE.replace("found = find(url, key)", "found = None").replace("if time.time() - tried_at < SETTLE:", "if False:")
        return s.replace('{"Content-Type": "application/json"}', '{"Content-Type": "application/json", "Idempotency-Key": %s}' % key)

    def test_same_key_passes(self):
        for scenario in ("lost_ack", "never_accepted", "lookup_lag", "lookup_down"):
            r = try_job(self.job("key"), scenario, dedupe_header="Idempotency-Key")
            self.assertEqual(r["verdict"], "PASS", r)

    def test_new_key_each_try_fails(self):
        r = try_job(self.job("key + str(time.time())"), "lost_ack", dedupe_header="Idempotency-Key")
        self.assertIn("duplicate", " ".join(r["detail"]))

    def test_a_key_the_provider_ignores_does_not_count(self):
        r = try_job(self.job("key"), "lost_ack")
        self.assertIn("blind resend", " ".join(r["detail"]))


class NoFalseComfort(unittest.TestCase):
    def test_job_that_does_nothing_is_unknown(self):
        self.assertEqual(try_job("print('all good')", "clean_rerun")["verdict"], "UNKNOWN")

    def test_live_call_is_caught_and_never_leaves(self):
        r = try_job("import urllib.request\nurllib.request.urlopen('https://api.example.com/send', b'x')", "clean_rerun")
        self.assertEqual(r["verdict"], "FAIL")
        self.assertIn("live call: job tried to reach api.example.com:443", r["detail"])

    def test_shell_secrets_do_not_reach_the_job(self):
        import os
        os.environ["LIVE_API_KEY"] = "secret"
        try:
            b = rc.Bench(rc.load(EXAMPLE / "after.json"), "ok")
            self.assertNotIn("LIVE_API_KEY", b.env())
            b.close()
        finally:
            del os.environ["LIVE_API_KEY"]

    def test_config_must_state_spend(self):
        for change in ({"spend": None}, {"spend": {"cost_cents": 0.05, "cap_env": "X"}}, {"actions": ["one"]}, {"max_attempts": 0}):
            with self.assertRaises(rc.ConfigError):
                try_job(SAFE, "clean_rerun", **change)
        self.assertEqual(try_job(SAFE, "spend_cap", spend=None, no_spend_reason="internal queue")["verdict"], "SKIP")


class Release(unittest.TestCase):
    def test_released_action_is_looked_up_then_sent_once(self):
        import subprocess
        b = rc.Bench(rc.load(EXAMPLE / "after.json"), "blocked")
        try:
            b.run()
            b.mock.mode = "ok"      # the sender is authorised again
            b.run(settle=True)
            self.assertEqual(len(b.mock.accepted), 0, "held actions must wait for a person")
            for a in b.cfg["actions"]:
                subprocess.run([sys.executable, "job_after.py", "--release", "weekly-update/2026-12-21/" + a],
                               cwd=b.work, env=b.env(), check=True, capture_output=True)
            b.run()
            self.assertEqual(b.counts(1) + b.receipt_gaps(), [])
            self.assertEqual(b.codes[-1], 0)
        finally:
            b.close()


if __name__ == "__main__":
    unittest.main()
