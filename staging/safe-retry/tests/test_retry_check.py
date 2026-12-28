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

BY_KEY = SAFE[SAFE.index("    query = urllib"):SAFE.index("    return hits[0]")]

# name: (old text, new text, scenario, words the finding must contain)
BREAKS = {
    "forgets it already sent": ('if state == "accepted":\n        return None', 'if state == "accepted":\n        db.execute("DELETE FROM actions WHERE key=?", (key,))\n        state, attempts = "new", 0', "clean_rerun", "duplicate"),
    "key has no date": ('"weekly-update/%s/%s" % (week, to)', '"weekly-update/%s" % to', "next_occurrence", "missing"),
    "resends without looking": ("found = find(url, key)", "found = None", "lost_ack", "blind resend"),
    "matches on the recipient alone": (BY_KEY, BY_KEY.replace('"reference": key', '"to": key.split("/")[-1]').replace('i.get("reference") == key', "True"), "earlier_twin", "missing"),
    "gives up after a timeout": ("if attempts >= MAX_ATTEMPTS:", "if True:", "never_accepted", "missing"),
    "keeps the ledger in memory": ("sqlite3.connect(LEDGER,", 'sqlite3.connect(":memory:",', "crash_after_send", "duplicate"),
    "trusts the first 'not found'": ("if time.time() - tried_at < SETTLE:", "if False:", "lookup_lag", "duplicate"),
    "reads a failed lookup as 'not sent'": ('return "outcome unknown and lookup failed"', "found = None", "lookup_down", "duplicate"),
    "never stops retrying": ("MAX_ATTEMPTS = 2 ", "MAX_ATTEMPTS = 99 ", "provider_down", "too many attempts"),
    "hides unfinished work": ("return 1 if problems else 0", "return 0", "provider_down", "silent"),
    "retries a refusal": ("if 400 <= e.code < 500", "if False and e.code", "blocked", "too many attempts"),
    "ignores the budget": ("if (reserved + 1) * COST_CENTS > cap:", "if False:", "spend_cap", "over budget"),
    "forgets unknown sends in the budget": ("COUNT(*) FROM actions WHERE week=?", "COUNT(*) FROM actions WHERE state='accepted' AND week=?", "spend_cap", "over budget"),
    "stops short of the budget": ("(reserved + 1) * COST_CENTS > cap", "(reserved + 2) * COST_CENTS > cap", "spend_cap", "under-spent"),
    "makes up a receipt": ('provider_id = json.load(r)["id"]', 'provider_id = "ok"', "clean_rerun", "false receipt"),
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
        self.assertEqual(len(results), 12)

    def test_usual_job_looks_fine_until_something_goes_wrong(self):
        got = {r["scenario"]: r["verdict"] for r in rc.run_all(rc.load(EXAMPLE / "before.json"))}
        self.assertEqual({k for k, v in got.items() if v == "PASS"}, {"clean_rerun", "next_occurrence"})
        self.assertEqual(sum(v == "FAIL" for v in got.values()), 10)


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
        broken = self.WIDE.replace('if (row or ("new", 0)) != (seen_state, seen_attempts):', "if False:")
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


WRAPPER = "import subprocess, sys\nsys.exit(subprocess.call([sys.executable, 'job_after.py']))\n"
WRAPPED = ["{python}", "-c", WRAPPER]
FORGETS = SAFE.replace("sqlite3.connect(LEDGER,", 'sqlite3.connect(":memory:",')


class HardToTestJobs(unittest.TestCase):
    """Jobs whose shape could fool the checker itself."""

    def test_crash_reaches_a_job_behind_a_wrapper(self):
        self.assertEqual(try_job(FORGETS, "crash_after_send", command=WRAPPED)["verdict"], "FAIL")
        self.assertEqual(try_job(SAFE, "crash_after_send", command=WRAPPED)["verdict"], "PASS")

    @unittest.skipUnless(shutil.which("timeout"), "needs GNU timeout")
    def test_crash_reaches_a_job_that_changed_process_group(self):
        wrapped = ["{python}", "-c", WRAPPER.replace("[sys", "['timeout', '60', sys")]
        self.assertEqual(try_job(FORGETS, "crash_after_send", command=wrapped)["verdict"], "FAIL")

    def test_endless_backoff_is_not_a_limit(self):
        slow = SAFE.replace("if time.time() - tried_at < SETTLE:", "if time.time() - tried_at < SETTLE * 2 ** (attempts - 1):")
        slow = slow.replace("MAX_ATTEMPTS = 2 ", "MAX_ATTEMPTS = 99 ")
        r = try_job(slow, "provider_down", max_attempts=3)
        self.assertEqual(r["verdict"], "FAIL", r)
        self.assertIn("too many attempts", " ".join(r["detail"]))

    def test_a_child_that_never_ends_cannot_hang_the_checker(self):
        import time
        hold = "import subprocess, sys, time\nsubprocess.Popen([sys.executable, '-c', 'import time; time.sleep(60)'])\ntime.sleep(60)"
        start = time.time()
        r = try_job(hold, "clean_rerun", run_timeout_seconds=1)
        self.assertNotEqual(r["verdict"], "PASS")
        self.assertLess(time.time() - start, 20)

    def test_a_noisy_job_is_judged_fairly(self):
        noisy = SAFE.replace("    url, week, cap = ", "    print('x' * 300000, flush=True)\n    url, week, cap = ")
        self.assertEqual(try_job(noisy, "crash_after_send")["verdict"], "PASS")

    def test_an_unreached_retry_limit_is_not_a_pass(self):
        r = try_job(SAFE, "provider_down", max_attempts=4)
        self.assertEqual(r["verdict"], "UNKNOWN", r)
        self.assertIn("never reached", r["detail"][0])

    def test_streamed_bodies_are_read(self):
        chunked = SAFE.replace('Request(url + "/messages", body, {', 'Request(url + "/messages", iter([body]), {"Transfer-Encoding": "chunked", ')
        self.assertNotEqual(chunked, SAFE)
        self.assertEqual(try_job(chunked, "clean_rerun")["verdict"], "PASS")


class ExampleJob(unittest.TestCase):
    def load(self):
        import importlib.util
        folder = pathlib.Path(tempfile.mkdtemp())
        self.addCleanup(shutil.rmtree, folder, True)
        shutil.copy(EXAMPLE / "job_after.py", folder)
        spec = importlib.util.spec_from_file_location("job_after_copy", folder / "job_after.py")
        job = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(job)
        self.addCleanup(job.db.close)
        return job, folder

    def test_a_run_cannot_claim_what_another_run_reconciled(self):
        job, _ = self.load()
        self.assertIsNone(job.claim("k", "w", 100, "new", 0))
        job.mark("k", "accepted", "mock-1", "reconciled")
        self.assertEqual(job.claim("k", "w", 100, "sending", 1), "another run has it")

    def test_the_ledger_stays_beside_the_script(self):
        job, folder = self.load()
        self.assertEqual(job.LEDGER, folder / "ledger.db")
        self.assertTrue((folder / "ledger.db").exists())

    def test_success_without_an_id_is_not_a_receipt(self):
        cfg = rc.load(EXAMPLE / "after.json")
        b = rc.Bench(cfg, "ok")
        try:
            b.mock.accept = lambda action, body, key: b.mock.accepted.append({"action": action, "item": dict(body, id=None)}) or {"id": None}
            b.run()
            self.assertEqual(b.receipts(), [])
            self.assertEqual(b.codes, [1])
            b.run(settle=True), b.run(settle=True)
            self.assertEqual(b.counts(1), [], "found without an ID must not be sent again")
        finally:
            b.close()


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
        for change in ({"spend": None}, {"spend": {"cost_cents": 0.05, "cap_env": "X"}}, {"actions": ["one"]}, {"max_attempts": 0},
                       {"env": {"N": 1}}, {"occurrences": [1, 2]}, {"spend": {}}, {"receipts": []},
                       {"env": None}, {"settle_seconds": "2"}, {"receipts": {"id_field": "id", "file": 3}}):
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
