import io
import json
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import publish_staged


def stage(root, entries, skills):
    (root / "publish.json").write_text(json.dumps({"skills": entries}))
    for name, fm_name in skills.items():
        (root / name).mkdir()
        (root / name / "SKILL.md").write_text(f"---\nname: {fm_name}\ndescription: d\n---\nbody\n")


class PlanTest(unittest.TestCase):
    def test_no_manifest_plans_nothing(self):
        with tempfile.TemporaryDirectory() as tmp:
            self.assertEqual(publish_staged.plan(Path(tmp)), [])

    def test_flags_each_problem_and_passes_a_good_entry(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            stage(root, [
                {"name": "good-one", "about": "a"},
                {"name": "Bad_Name", "about": "a"},
                {"name": "missing", "about": "a"},
                {"name": "mismatch", "about": "a"},
                {"name": "no-about"},
            ], {"good-one": "good-one", "mismatch": "other", "no-about": "no-about"})
            problems = {e["name"]: p for e, p in publish_staged.plan(root)}
            self.assertIsNone(problems["good-one"])
            self.assertIn("lowercase", problems["Bad_Name"])
            self.assertIn("missing", problems["missing"])
            self.assertIn("does not match", problems["mismatch"])
            self.assertIn("about", problems["no-about"])

    def test_unlisted_folders_are_ignored(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            stage(root, [{"name": "listed", "about": "a"}], {"listed": "listed", "draft": "draft"})
            self.assertEqual([e["name"] for e, _ in publish_staged.plan(root)], ["listed"])


class TopicsTest(unittest.TestCase):
    def test_base_topics_first_no_duplicates_capped(self):
        t = publish_staged.topics_for({"topics": ["claude-code", "dedup"] + [f"t{i}" for i in range(30)]})
        self.assertEqual(t[:6], publish_staged.BASE_TOPICS)
        self.assertEqual(t.count("claude-code"), 1)
        self.assertIn("dedup", t)
        self.assertEqual(len(t), 20)


class MainTest(unittest.TestCase):
    def test_apply_without_token_only_plans(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            stage(root, [{"name": "good-one", "about": "a"}], {"good-one": "good-one"})
            with mock.patch.dict("os.environ", {"GH_TOKEN": ""}), \
                    mock.patch.object(publish_staged, "publish") as pub:
                self.assertEqual(publish_staged.main(["--apply", "--staging", tmp]), 0)
                pub.assert_not_called()

    def test_invalid_entry_fails_the_run(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            stage(root, [{"name": "missing", "about": "a"}], {})
            self.assertEqual(publish_staged.main(["--staging", tmp]), 1)


class OwnerTest(unittest.TestCase):
    def test_org_owner_creates_through_the_org_endpoint(self):
        calls = []

        def fake_gh(*args, data=None, ok_missing=False, token=None):
            calls.append(args)
            if args[1] == "repos/skill-smith/x":
                return None
            if args[1] == "users/skill-smith":
                return '{"type": "Organization"}'
            return "{}"

        with tempfile.TemporaryDirectory() as tmp:
            folder = Path(tmp) / "x"
            folder.mkdir()
            (folder / "SKILL.md").write_text("---\nname: x\n---\n")
            with mock.patch.object(publish_staged, "gh", side_effect=fake_gh), \
                    mock.patch.object(publish_staged.subprocess, "run"):
                publish_staged.publish({"name": "x", "about": "a"}, folder, "skill-smith", "tok")
        self.assertIn("orgs/skill-smith/repos", [c[1] for c in calls])
        self.assertNotIn("user/repos", [c[1] for c in calls])

    def test_default_owner_is_skill_smith(self):
        with mock.patch.dict("os.environ", {}, clear=False):
            import os
            os.environ.pop("SKILL_REPO_OWNER", None)
            with tempfile.TemporaryDirectory() as tmp:
                stage(Path(tmp), [{"name": "good-one", "about": "a"}], {"good-one": "good-one"})
                out = io.StringIO()
                with mock.patch("sys.stdout", out):
                    publish_staged.main(["--staging", tmp])
        self.assertIn("skill-smith/good-one", out.getvalue())


class HardeningTest(unittest.TestCase):
    def test_validator_never_sees_tokens(self):
        with mock.patch.dict("os.environ", {"GH_TOKEN": "secret", "DISPATCH_TOKEN": "d"}), \
                mock.patch.object(publish_staged.subprocess, "run") as run:
            run.return_value = mock.Mock(stdout="OK", returncode=0)
            publish_staged.validate("check_skill.py", Path("x"))
        env = run.call_args.kwargs["env"]
        self.assertNotIn("GH_TOKEN", env)
        self.assertNotIn("DISPATCH_TOKEN", env)

    def test_existing_repo_gets_metadata_but_no_push(self):
        calls = []

        def fake_gh(*args, data=None, ok_missing=False, token=None):
            calls.append(args)
            return '{"size": 12}' if args[1] == "repos/skill-smith/x" else "{}"

        with mock.patch.object(publish_staged, "gh", side_effect=fake_gh), \
                mock.patch.object(publish_staged, "push_folder") as push:
            result = publish_staged.publish({"name": "x", "about": "a"}, Path("x"), "skill-smith", "t")
        push.assert_not_called()
        self.assertIn("metadata refreshed", result)
        self.assertIn("repos/skill-smith/x/topics", [c[3] for c in calls if len(c) > 3])
        self.assertTrue(any("homepage=https://skillsmith.tech/x/" in c for c in calls))

    def test_unlisted_owner_gets_no_homepage(self):
        with mock.patch.object(publish_staged, "gh", return_value="{}") as gh:
            publish_staged.set_metadata({"name": "x", "about": "a"}, "someone", "someone/x", "x")
        self.assertFalse(any("homepage" in str(c) for c in gh.call_args_list))


if __name__ == "__main__":
    unittest.main()
