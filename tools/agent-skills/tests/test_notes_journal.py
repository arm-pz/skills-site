"""Keep journal controls usable without the global motion script.

Design references (public guidance only):
- https://github.com/emilkowalski/skills (intentional, responsive motion)
- https://interfaces.dev/skills (viewport, typography, accessibility review)
"""
from pathlib import Path
import os
import re
import unittest

ROOT = Path(os.environ["JOURNAL_TEST_ROOT"]) if "JOURNAL_TEST_ROOT" in os.environ else Path(__file__).resolve().parents[3]
PAGES = ["notes/index.html", "notes/ai-skill-static-checks/index.html",
         "notes/skill-test-results/index.html", "notes/web-preflight/index.html"]


class JournalCraftTest(unittest.TestCase):
    def test_all_pages_keep_native_navigation_and_anchor_targets(self):
        for path in PAGES:
            with self.subTest(path=path):
                html = (ROOT / path).read_text(encoding="utf-8")
                ids = re.findall(r'\bid="([^"]+)"', html)
                self.assertEqual(len(ids), len(set(ids)))
                for target in re.findall(r'href="#([^"]+)"', html):
                    self.assertIn(target, ids)
                self.assertIn('<main id="journal-main" tabindex="-1">', html)
                self.assertIn('href="#journal-main">Skip to main content', html)
                desktop = re.search(r'<div class="nav-links">(.*?)</div>', html, re.S).group(1)
                cta = re.search(r'<div class="nav-cta">(.*?)</div>', html, re.S).group(1)
                mobile = re.search(r'<div class="journal-menu-panel"[^>]*>(.*?)</div>', html, re.S).group(1)
                hrefs = lambda s: sorted(re.findall(r'href="([^"]+)"', s))
                self.assertEqual(hrefs(desktop + cta), hrefs(mobile))
                self.assertNotIn('src="/assets/site.js"', html)
                self.assertIn('src="/assets/notes.js"', html)
                if path != PAGES[0]:
                    self.assertLess(html.index('class="journal-rail"'), html.index('class="story-body"'))
                    self.assertIn('<details class="journal-toc" open>', html)

    def test_benchmark_is_truthful_without_javascript(self):
        for path in PAGES[:2]:
            with self.subTest(path=path):
                html = (ROOT / path).read_text(encoding="utf-8")
                grid = re.search(r'<div class="proof-grid"[^>]*>(.*?)</div>', html, re.S).group(1)
                self.assertEqual(len(re.findall(r'<span class="is-pass">', grid)), 69)
                self.assertEqual(len(re.findall(r'<span class="is-fail">', grid)), 42)
                self.assertEqual(len(re.findall(r'<span class="is-open">', grid)), 1)
                self.assertEqual(len(re.findall(r'<span\b', grid)), 112)
                self.assertIn('One tile represents one recorded skill verdict.', html)

    def test_install_command_is_still_visible_without_clipboard(self):
        html = (ROOT / PAGES[1]).read_text(encoding="utf-8")
        self.assertIn('<pre><code>npx skills add skill-smith/fix-skill-checks</code></pre>', html)
        self.assertIn('type="button" hidden aria-label="Copy install command"', html)
        self.assertIn('role="status" aria-live="polite"', html)


if __name__ == "__main__":
    unittest.main()
