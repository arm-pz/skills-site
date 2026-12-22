import re
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
PAGES = {
    "privacy": ROOT / "privacy" / "index.html",
    "terms": ROOT / "terms" / "index.html",
    "support": ROOT / "support" / "index.html",
    "mcp": ROOT / "mcp" / "index.html",
}


class DirectoryPagesTest(unittest.TestCase):
    def test_pages_exist_and_link_each_other(self):
        for name, path in PAGES.items():
            self.assertTrue(path.is_file(), f"missing {path.relative_to(ROOT)}")
            text = path.read_text(encoding="utf-8")
            self.assertIn(f'href="https://skillsmith.tech/{name}/"', text)
            for other in ("/privacy/", "/terms/", "/support/", "/mcp/"):
                self.assertIn(f'href="{other}"', text)

    def test_privacy_states_the_verified_limits(self):
        text = PAGES["privacy"].read_text(encoding="utf-8")
        for needle in (
            "Abdul Rahman P Z",
            "founder@skillsmith.tech",
            "mcp.skillsmith.tech/mcp",
            "do not log request bodies",
            "do not store prompts",
            "do not sell user data",
            "Cloudflare",
            "December 2026",
        ):
            self.assertIn(needle, text)
        self.assertNotRegex(text, re.compile(r"google-analytics|gtag|plausible", re.I))

    def test_mcp_lists_the_v1_tools(self):
        text = PAGES["mcp"].read_text(encoding="utf-8")
        for tool in ("search_skills", "get_skill", "read_skill", "list_workflows",
                     "get_workflow", "get_install_command", "list_mods"):
            self.assertIn(tool, text)
        self.assertIn("https://mcp.skillsmith.tech/mcp", text)
        self.assertIn("https://github.com/arm-pz/caffeinity-skills/tree/main/mcp", text)


if __name__ == "__main__":
    unittest.main()
