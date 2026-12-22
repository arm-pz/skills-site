import json
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import gen_page

SOURCE = {
    "description": "Edits <script>alert(1)</script> & proofs, with 'quotes' and </script>.",
    "files": [{"path": "SKILL.md", "lines": 12, "bytes": 340},
              {"path": "scripts/check.py", "lines": 40, "bytes": 900}],
    "fileCount": 2,
    "lines": 52,
    "bytes": 2048,
    "license": "MIT",
    "commit": "a" * 40,
    "sha256": "b" * 64,
}
ENTRY = {
    "name": "demo", "repo": "arm-pz/demo", "path": "skills/demo",
    "group": "writing-growth", "tag": "editorial", "title": "Demo Skill",
    "blurb": "A demo.", "stats": "2 files",
    "install": "npx skills add arm-pz/demo", "page": "generated", "order": 1,
    "pageSource": SOURCE,
}


QUALITY = {"version": "1.2.0", "commit": "abcdef1", "updated": "2026-10-24",
           "notFor": ["prose editing", "final <pdf> output"]}
TESTED = {"date": "2026-10-23", "target": "example.com", "result": "Found 2 issues.",
          "evidence": "/#proof"}


class QualityBlockTest(unittest.TestCase):
    def test_full_record(self):
        out = gen_page.quality_html(dict(ENTRY, quality=QUALITY, tested=TESTED),
                                    {"demo": {"fail": [], "warn": ["long"]}})
        for text in ("1.2.0<small>commit abcdef1</small>", "24 Oct 2026",
                     "Passing<small>1 warning, no failures.", "23 Oct 2026, on example.com",
                     '<a href="/#proof">See the run</a>', "<li>Prose editing</li>",
                     "<li>Final &lt;pdf&gt; output</li>", gen_page.AGENTS):
            self.assertIn(text, out)

    def test_missing_data_is_said_not_guessed(self):
        out = gen_page.quality_html(dict(ENTRY, pageSource=dict(SOURCE, description="Edits.")))
        for text in ("Unversioned<small>commit aaaaaaa</small>", "Updated</dt><dd>Not recorded yet",
                     "Not checked yet", "No public run yet", "None stated in its description"):
            self.assertIn(text, out)

    def test_latest_partial_is_visible_with_or_without_a_passing_example(self):
        partial = {"date": "2026-11-13", "target": "example.com", "result": "Skipped one step.",
                   "evidence": "https://example.com/report", "verdict": "PARTIAL"}
        out = gen_page.quality_html(dict(ENTRY, latestRun=partial))
        self.assertIn("<strong>PARTIAL</strong> · 13 Nov 2026", out)
        self.assertIn('href="https://example.com/report"', out)
        out = gen_page.quality_html(dict(ENTRY, latestRun=partial, tested=TESTED))
        self.assertIn("<dt>Passing example</dt><dd>23 Oct 2026", out)
        self.assertIn('href="/#proof"', out)

    def test_passing_report_is_only_shown_once(self):
        out = gen_page.quality_html(dict(ENTRY, latestRun=dict(TESTED, verdict="PASS"), tested=TESTED))
        self.assertIn("<strong>PASS</strong>", out)
        self.assertEqual(out.count('href="/#proof"'), 1)

    def test_pairs_with_is_labelled_third_party(self):
        pair = {"name": "Tool & Co", "url": "https://example.com/tool", "for": "rankings.",
                "needs": "Needs an API key."}
        out = gen_page.quality_html(dict(ENTRY, pairsWith=[pair]))
        self.assertIn('<a href="https://example.com/tool" target="_blank" rel="noopener">Tool &amp; Co</a> for rankings.', out)
        self.assertIn("Third-party, not made by Skillsmith by Caffeinity. Needs an API key.", out)
        self.assertNotIn("Pairs with", gen_page.quality_html(ENTRY))

    def test_reading_is_credited_and_escaped(self):
        item = {"title": "Skills & Subagents", "url": "https://example.com/post", "by": "A. Writer",
                "for": "the context budget."}
        out = gen_page.quality_html(dict(ENTRY, reading=[item]))
        self.assertIn('<a href="https://example.com/post" target="_blank" rel="noopener">Skills &amp; Subagents</a> '
                      'by A. Writer, for the context budget.', out)
        self.assertIn("Written by someone else", out)
        self.assertNotIn("Further reading", gen_page.quality_html(ENTRY))

    def test_failing_check_and_mod(self):
        out = gen_page.quality_html(dict(ENTRY, quality=QUALITY), {"demo": {"fail": ["x"], "warn": []}})
        self.assertIn('<span class="qb-flag fail">1 failing</span>', out)
        mod = gen_page.quality_html(dict(ENTRY, kind="mod", quality=dict(QUALITY, version="0.1.0")),
                                    {"demo": {"fail": ["x"]}})
        self.assertIn("Not covered", mod)
        self.assertIn("installed as a plugin", mod)

    def test_generated_page_carries_the_block_once(self):
        out = gen_page.render_page(dict(ENTRY, quality=QUALITY))
        self.assertEqual(out.count(gen_page.QUALITY_START), 1)
        self.assertEqual(out.count(gen_page.QUALITY_CSS_START), 1)

    def test_generated_page_leads_with_the_run_prompt(self):
        out = gen_page.render_page(dict(ENTRY, quality=QUALITY, runExample="tidy this: <text>"))
        self.assertIn("Run demo from skillsmith.tech and tidy this: &lt;text&gt;.", out)
        self.assertLess(out.index(gen_page.RUN_START), out.index('class="install-line"'))
        self.assertIn('href="/demo/run.txt"', out)
        self.assertIn('href="/raw/demo/SKILL.md"', out)

    def test_mod_page_has_no_run_prompt(self):
        out = gen_page.run_html(dict(ENTRY, kind="mod"))
        self.assertNotIn("skillsmith.tech and", out)

    def test_bespoke_page_only_its_regions_change(self):
        page = ("<head><title>x</title>" + gen_page.QUALITY_CSS_START + "old" + gen_page.QUALITY_CSS_END
                + "</head><p>hand-written</p>" + gen_page.RUN_START + "old" + gen_page.RUN_END
                + gen_page.QUALITY_START + "old" + gen_page.QUALITY_END
                + "<footer>kept</footer>")
        out = gen_page.render_bespoke(dict(ENTRY, page="bespoke", quality=QUALITY), page)
        self.assertNotIn("old", out)
        self.assertIn("<p>hand-written</p>", out)
        self.assertIn("<footer>kept</footer>", out)
        self.assertEqual(out, gen_page.render_bespoke(dict(ENTRY, page="bespoke", quality=QUALITY), out))
        with self.assertRaises(SystemExit):
            gen_page.render_bespoke(ENTRY, "<p>no markers</p>")

    def test_check_flags_a_stale_bespoke_block(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            entry = dict(ENTRY, page="bespoke", quality=QUALITY)
            (root / "demo").mkdir()
            page = gen_page.render_bespoke(
                entry, gen_page.QUALITY_CSS_START + gen_page.QUALITY_CSS_END
                + gen_page.RUN_START + gen_page.RUN_END
                + gen_page.QUALITY_START + gen_page.QUALITY_END)
            (root / "demo/index.html").write_text(page, encoding="utf-8")
            manifest = {"skills": [entry]}
            self.assertEqual(gen_page.check_pages(root, manifest), [])
            entry["quality"] = dict(QUALITY, version="2.0.0")
            self.assertEqual(gen_page.check_pages(root, manifest), ["demo"])
            gen_page.write_pages(root, manifest)
            self.assertEqual(gen_page.check_pages(root, manifest), [])


class GenPageTest(unittest.TestCase):
    def test_title_default_and_description_escaping(self):
        out = gen_page.render_page(ENTRY)
        self.assertIn("<title>Demo Skill — AI Agent Skill for Claude Code and Codex</title>", out)
        self.assertNotIn("<script>alert(1)</script>", out)
        self.assertIn("&lt;script&gt;alert(1)&lt;/script&gt;", out)
        self.assertIn("&amp;", out)

    def test_mod_page_says_mod_not_skill(self):
        out = gen_page.render_page(dict(ENTRY, kind="mod", install="/plugin install demo"))
        self.assertIn("<title>Demo Skill — Claude Code mod</title>", out)
        self.assertIn("is an open Claude Code mod", out)
        self.assertIn("read its hooks before you install it", out)
        self.assertNotIn("plain text your agent reads", out)

    def test_jsonld_is_valid_and_escapes_script_close(self):
        out = gen_page.render_page(ENTRY)
        self.assertIn("<\\/script>", out)
        self.assertNotIn("</script>\n</script>", out)
        self.assertIn('"price": "0"', out)

    def test_non_osi_license_omits_offer(self):
        entry = dict(ENTRY, pageSource=dict(SOURCE, license="NOASSERTION"))
        out = gen_page.render_page(entry)
        self.assertNotIn('"offers"', out)
        self.assertIn("see LICENSE", out)

    def test_meta_description_is_155_or_less(self):
        self.assertLessEqual(len(gen_page.meta_description(SOURCE["description"])), 156)

    def test_split_description_parts(self):
        text = ('Use when you need a crawl. Runs a bounded crawl. Trigger phrases include '
                '"crawl the site" and "audit links". Not for rankings; Core Web Vitals.')
        purpose, when, says, nots = gen_page.split_description(text)
        self.assertEqual(purpose, "Runs a bounded crawl.")
        self.assertEqual(when, "you need a crawl")
        self.assertEqual(says, ["crawl the site", "audit links"])
        self.assertEqual(nots, ["rankings", "Core Web Vitals"])
        _, _, _, nots = gen_page.split_description(
            "Does X. Not for writing copy (wordsmith), or finding the ICP.")
        self.assertEqual(nots, ["writing copy (wordsmith)", "finding the ICP"])

    def test_related_lists_group_siblings(self):
        other = dict(ENTRY, name="other", title="Other", blurb="Sibling.", order=2)
        hidden = dict(ENTRY, name="gone", page="none", order=3)
        manifest = {"groups": [{"id": "writing-growth", "title": "Writing & Growth"}],
                    "skills": [ENTRY, other, hidden]}
        out = gen_page.render_page(ENTRY, manifest)
        self.assertIn("More in Writing &amp; Growth", out)
        self.assertIn('href="/other/"', out)
        self.assertNotIn('href="/gone/"', out)

    def test_license_detection(self):
        self.assertEqual(gen_page.detect_license("MIT License\n\nPermission is hereby granted"),
                         "MIT")
        self.assertEqual(gen_page.detect_license("Apache License\nVersion 2.0"), "Apache-2.0")
        self.assertEqual(gen_page.detect_license("something else"), "NOASSERTION")


if __name__ == "__main__":
    unittest.main()
