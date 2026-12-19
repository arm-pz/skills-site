import hashlib
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import discover


class AssignmentTest(unittest.TestCase):
    def test_group_table(self):
        cases = {
            "resume-screener": "career",
            "seo-helper": "seo-search",
            "findable-helper": "publish-discover",
            "newsletter-writer": "writing-growth",
            "cold-inbox": "outbound",
            "study-coach": "thinking-learning",
            "deploy-audit": "ship-checks",
            "widget-maker": "skill-authoring",
        }
        for name, group in cases.items():
            self.assertEqual(discover.assign_group(name, ""), group, name)

    def test_tag_follows_group(self):
        self.assertEqual(discover.assign_tag("seo-search", "seo-x", ""), "seo")
        self.assertEqual(discover.assign_tag("publish-discover", "findable-x", ""), "discovery")
        self.assertEqual(discover.assign_tag("publish-discover", "pipeline-x", ""), "publishing")
        self.assertEqual(discover.assign_tag("writing-growth", "wordsmith-x", ""), "editorial")
        self.assertEqual(discover.assign_tag("ship-checks", "website-x", ""), "build")
        self.assertEqual(discover.assign_tag("ship-checks", "perf-x", ""), "release")
        self.assertEqual(discover.assign_tag("thinking-learning", "arena-x", ""), "arena")
        self.assertEqual(discover.assign_tag("skill-authoring", "x", ""), "authoring")

    def test_blurb_is_one_sentence_and_capped(self):
        text = "First sentence here. Second sentence."
        self.assertEqual(discover.draft_blurb(text), "First sentence here.")
        self.assertLessEqual(len(discover.draft_blurb("x " * 400)), 241)

    def test_measure_reads_repo_license_and_commit(self):
        files = {
            "SKILL.md": b"---\nname: demo\ndescription: A demo.\n---\n",
            "LICENSE": b"MIT License\n",
            "extra.txt": b"x\n",
        }
        original = discover.gh
        discover.gh = lambda *args, **kwargs: '{"sha": "' + "a" * 40 + '"}'
        try:
            source, blob = discover.measure("demo", files, ".")
        finally:
            discover.gh = original
        self.assertEqual(source["license"], "MIT")
        self.assertEqual(source["fileCount"], 2)
        self.assertEqual(source["commit"], "a" * 40)
        self.assertEqual(source["sha256"], hashlib.sha256(blob).hexdigest())


    def test_measure_reads_a_mod_plugin_json(self):
        files = {
            "mods/gate-mod/.claude-plugin/plugin.json": b'{"name": "gate-mod", "description": "Holds deploys."}',
            "mods/gate-mod/hooks/register.js": b"export default {}\n",
            "LICENSE": b"MIT License\n",
        }
        original = discover.gh
        discover.gh = lambda *args, **kwargs: '{"sha": "' + "a" * 40 + '"}'
        try:
            source, _ = discover.measure("market", files, "mods/gate-mod")
        finally:
            discover.gh = original
        self.assertEqual(source["description"], "Holds deploys.")
        self.assertEqual(source["fileCount"], 2)
        self.assertIsNone(discover.entry_point(files, "mods/none"))

    def test_quality_reads_a_mod_version(self):
        files = {"mods/gate-mod/.claude-plugin/plugin.json":
                 b'{"name": "gate-mod", "version": "0.3.0", "description": "Holds deploys."}'}
        self.assertEqual(discover.quality(files, "mods/gate-mod", "d" * 40, "2026-10-25"),
                         {"version": "0.3.0", "commit": "ddddddd", "updated": "2026-10-25",
                          "notFor": [], "files": [".claude-plugin/plugin.json"]})

    def test_run_example_comes_from_the_trigger_wording(self):
        self.assertEqual(discover.derive_run_example(
            "Plans reels. Use whenever the user says turn this into trial reels, make versions."),
            "turn this into trial reels")
        self.assertEqual(discover.derive_run_example(
            'Writes hooks. Use when someone asks "write a hook for my post" or similar.'),
            "write a hook for my post")
        self.assertIsNone(discover.derive_run_example("Does a thing."))

    def test_video_skills_group_with_content(self):
        self.assertEqual(discover.assign_group("cut-trial-variants",
                         "Turn one source video into distinct Instagram trial reel variants."),
                         "writing-growth")


if __name__ == "__main__":
    unittest.main()
