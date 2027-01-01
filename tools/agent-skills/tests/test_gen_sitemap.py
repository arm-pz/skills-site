import sys
import unittest
import xml.etree.ElementTree as ET
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import gen_sitemap

MANIFEST = {
    "skills": [
        {"name": "alpha", "page": "bespoke", "order": 2},
        {"name": "beta", "page": "none", "order": 3},
        {"name": "gamma", "page": "generated", "order": 1},
    ]
}


class SitemapTest(unittest.TestCase):
    def test_url_set_and_order(self):
        self.assertEqual([u for u, _ in gen_sitemap.urls(MANIFEST)],
                         ["https://skillsmith.tech/",
                          "https://skillsmith.tech/pr-graph/",
                          "https://skillsmith.tech/work/",
                          "https://skillsmith.tech/story/",
                          "https://skillsmith.tech/notes/",
                          "https://skillsmith.tech/notes/web-preflight/",
                          "https://skillsmith.tech/notes/skill-test-results/",
                          "https://skillsmith.tech/notes/ai-skill-static-checks/",
                          "https://skillsmith.tech/skills/",
                          "https://skillsmith.tech/mods/",
                          "https://skillsmith.tech/workflows/",
                          "https://skillsmith.tech/seo/",
                          "https://skillsmith.tech/check/",
                          "https://skillsmith.tech/prose/",
                          "https://skillsmith.tech/checks/",
                          "https://skillsmith.tech/map/",
                          "https://skillsmith.tech/seo-check/",
                          "https://skillsmith.tech/resume/",
                          "https://skillsmith.tech/list/",
                          "https://skillsmith.tech/runs/",
                          "https://skillsmith.tech/make/",
                          "https://skillsmith.tech/privacy/",
                          "https://skillsmith.tech/terms/",
                          "https://skillsmith.tech/support/",
                          "https://skillsmith.tech/mcp/",
                          "https://skillsmith.tech/gamma/",
                          "https://skillsmith.tech/alpha/"])

    def test_run_pages_follow_the_skill_pages(self):
        self.assertEqual([u for u, _ in gen_sitemap.urls(MANIFEST, ["alpha"])][-2:],
                         ["https://skillsmith.tech/alpha/", "https://skillsmith.tech/runs/alpha/"])

    def test_xml_parses(self):
        xml = gen_sitemap.render(MANIFEST, lambda path: "2026-10-21")
        root = ET.fromstring(xml)
        locs = [el.text for el in root.iter(
            "{http://www.sitemaps.org/schemas/sitemap/0.9}loc")]
        self.assertEqual(len(locs), 27)


if __name__ == "__main__":
    unittest.main()
