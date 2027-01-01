import hashlib
import json
import shutil
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import check_dist
import skilllib


def entry(name, digest):
    return {"name": name, "description": "x", "type": "archive",
            "url": f"https://skillsmith.tech/agent-skills/{name}.tar.gz",
            "digest": f"sha256:{digest}"}


class CheckDistTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.root = Path(self.tmp.name)
        (self.root / "site").mkdir()
        (self.root / "out").mkdir()
        (self.root / "dist/agent-skills").mkdir(parents=True)
        (self.root / "dist/.well-known/agent-skills").mkdir(parents=True)
        blobs = {n: skilllib.pack({"SKILL.md": f"---\nname: {n}\ndescription: x\n---\n".encode()})
                 for n in ("alpha", "beta")}
        for name, blob in blobs.items():
            (self.root / "out" / f"{name}.tar.gz").write_bytes(blob)
            shutil.copyfile(self.root / "out" / f"{name}.tar.gz",
                            self.root / "dist/agent-skills" / f"{name}.tar.gz")
        index = {"$schema": skilllib.INDEX_SCHEMA,
                 "skills": [entry(n, skilllib.sha256_hex(b)) for n, b in blobs.items()]}
        text = json.dumps(index)
        (self.root / "out/index.json").write_text(text)
        (self.root / "dist/agent-skills/index.json").write_text(text)
        (self.root / "dist/.well-known/agent-skills/index.json").write_text(text)
        manifest = {
            "schema": 1, "site": skilllib.SITE,
            "groups": [{"id": "writing-growth", "title": "Writing", "descriptor": "x", "order": 1}],
            "skills": [
                {"name": "alpha", "repo": "arm-pz/alpha", "path": ".", "group": "writing-growth",
                 "tag": "editorial", "title": "Alpha", "blurb": "A.", "stats": "1",
                 "install": "npx skills add arm-pz/alpha", "page": "bespoke", "order": 1},
                {"name": "beta", "repo": "arm-pz/beta", "path": ".", "group": "writing-growth",
                 "tag": "editorial", "title": "Beta", "blurb": "B.", "stats": "1",
                 "install": "npx skills add arm-pz/beta", "page": "bespoke", "order": 2},
            ],
        }
        (self.root / "site/skills.json").write_text(json.dumps(manifest))
        (self.root / "dist/llms.txt").write_text(skilllib.llms_txt(manifest), encoding="utf-8")
        (self.root / "dist/llms-full.txt").write_text(skilllib.llms_full_txt(manifest), encoding="utf-8")
        (self.root / "out/sitemap.xml").write_text(
            '<?xml version="1.0"?><urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">'
            '<url><loc>https://skillsmith.tech/</loc></url>'
            '<url><loc>https://skillsmith.tech/pr-graph/</loc></url>'
            '<url><loc>https://skillsmith.tech/work/</loc></url>'
            '<url><loc>https://skillsmith.tech/story/</loc></url>'
            '<url><loc>https://skillsmith.tech/notes/</loc></url>'
            '<url><loc>https://skillsmith.tech/notes/web-preflight/</loc></url>'
            '<url><loc>https://skillsmith.tech/notes/skill-test-results/</loc></url>'
            '<url><loc>https://skillsmith.tech/notes/ai-skill-static-checks/</loc></url>'
            '<url><loc>https://skillsmith.tech/skills/</loc></url>'
            '<url><loc>https://skillsmith.tech/mods/</loc></url>'
            '<url><loc>https://skillsmith.tech/workflows/</loc></url>'
            '<url><loc>https://skillsmith.tech/seo/</loc></url>'
            '<url><loc>https://skillsmith.tech/check/</loc></url>'
            '<url><loc>https://skillsmith.tech/prose/</loc></url>'
            '<url><loc>https://skillsmith.tech/checks/</loc></url>'
            '<url><loc>https://skillsmith.tech/map/</loc></url>'
            '<url><loc>https://skillsmith.tech/seo-check/</loc></url>'
            '<url><loc>https://skillsmith.tech/resume/</loc></url>'
            '<url><loc>https://skillsmith.tech/list/</loc></url>'
            '<url><loc>https://skillsmith.tech/runs/</loc></url>'
            '<url><loc>https://skillsmith.tech/make/</loc></url>'
            '<url><loc>https://skillsmith.tech/privacy/</loc></url>'
            '<url><loc>https://skillsmith.tech/terms/</loc></url>'
            '<url><loc>https://skillsmith.tech/support/</loc></url>'
            '<url><loc>https://skillsmith.tech/mcp/</loc></url>'
            '<url><loc>https://skillsmith.tech/alpha/</loc></url>'
            '<url><loc>https://skillsmith.tech/beta/</loc></url>'
            "</urlset>")
        shutil.copyfile(self.root / "out/sitemap.xml", self.root / "dist/sitemap.xml")
        for name in ("alpha", "beta"):
            (self.root / "dist" / name).mkdir()
            (self.root / "dist" / name / "index.html").write_text(
                f"<title>{name}</title>")
        (self.root / "dist/index.html").write_text('<a href="/skills/">all</a>')
        for name in ("skills", "mods", "workflows"):
            (self.root / "dist" / name).mkdir()
        self.write_section("skills", 2, '<a href="/alpha/">a</a><a href="/beta/">b</a>')
        self.write_section("mods", 0)
        (self.root / "dist/workflows/index.html").write_text("<title>workflows</title>")
        (self.root / "dist/pr-graph").mkdir()
        (self.root / "dist/pr-graph/index.html").write_text("<title>PR Graph</title>")
        (self.root / "dist/work").mkdir()
        (self.root / "dist/work/index.html").write_text("<title>work</title>")
        (self.root / "dist/story").mkdir()
        (self.root / "dist/story/index.html").write_text("<title>story</title>")
        (self.root / "dist/notes/web-preflight").mkdir(parents=True)
        (self.root / "dist/notes/index.html").write_text("<title>notes</title>")
        (self.root / "dist/notes/web-preflight/index.html").write_text("<title>note</title>")
        (self.root / "dist/notes/skill-test-results").mkdir()
        (self.root / "dist/notes/skill-test-results/index.html").write_text("<title>results</title>")
        (self.root / "dist/notes/ai-skill-static-checks").mkdir()
        (self.root / "dist/notes/ai-skill-static-checks/index.html").write_text("<title>static check note</title>")
        (self.root / "dist/seo").mkdir()
        (self.root / "dist/seo/index.html").write_text("<title>seo</title>")
        (self.root / "dist/check").mkdir()
        (self.root / "dist/check/index.html").write_text("<title>check</title>")
        (self.root / "dist/prose").mkdir()
        (self.root / "dist/prose/index.html").write_text("<title>prose</title>")
        for name in ("checks", "map", "seo-check", "resume", "list", "runs", "make",
                     "privacy", "terms", "support", "mcp"):
            (self.root / "dist" / name).mkdir()
            (self.root / "dist" / name / "index.html").write_text(f"<title>{name}</title>")
        for name in ("404.html", "_headers"):
            (self.root / "dist" / name).write_text("x")
        (self.root / "dist/_redirects").write_text("")
        (self.root / "dist/.well-known/skills.json").write_text("{}")
        (self.root / "dist/fonts").mkdir()
        (self.root / "dist/fonts/fonts.css").write_text("x")

    def write_section(self, name, cards, links=""):
        (self.root / "dist" / name / "index.html").write_text(
            links + '<div class="skill"></div>' * cards
            + '<script type="application/ld+json">{"numberOfItems": %d}</script>' % cards)

    def tearDown(self):
        self.tmp.cleanup()

    def test_valid_tree_passes(self):
        self.assertEqual(check_dist.check(self.root), [])

    def test_mod_page_without_archive_passes(self):
        path = self.root / "site/skills.json"
        manifest = json.loads(path.read_text())
        manifest["skills"].append(
            {"name": "watch", "repo": "arm-pz/watch", "path": ".", "kind": "mod",
             "group": "writing-growth", "tag": "editorial", "title": "Watch", "blurb": "W.",
             "stats": "1", "install": "/plugin install watch", "page": "bespoke", "order": 3})
        path.write_text(json.dumps(manifest))
        (self.root / "dist/llms.txt").write_text(skilllib.llms_txt(manifest), encoding="utf-8")
        (self.root / "dist/llms-full.txt").write_text(skilllib.llms_full_txt(manifest), encoding="utf-8")
        sitemap = (self.root / "out/sitemap.xml").read_text().replace(
            "</urlset>", "<url><loc>https://skillsmith.tech/watch/</loc></url></urlset>")
        (self.root / "out/sitemap.xml").write_text(sitemap)
        (self.root / "dist/sitemap.xml").write_text(sitemap)
        (self.root / "dist/watch").mkdir()
        (self.root / "dist/watch/index.html").write_text("<title>watch</title>")
        self.write_section("mods", 1, '<a href="/watch/">w</a>')
        self.assertEqual(check_dist.check(self.root), [])

    def test_missing_404_fails(self):
        (self.root / "dist/404.html").unlink()
        self.assertTrue(check_dist.check(self.root))

    def test_missing_static_page_fails(self):
        shutil.rmtree(self.root / "dist/work")
        self.assertTrue(check_dist.check(self.root))

    def test_digest_mismatch_fails(self):
        (self.root / "dist/agent-skills/alpha.tar.gz").write_bytes(b"changed")
        self.assertTrue(check_dist.check(self.root))

    def test_missing_page_fails(self):
        shutil.rmtree(self.root / "dist/beta")
        self.assertTrue(check_dist.check(self.root))

    def test_broken_reference_on_any_page_fails(self):
        (self.root / "dist/workflows/index.html").write_text('<a href="/ghost/">g</a>')
        self.assertTrue(check_dist.check(self.root))

    def test_stale_jsonld_count_fails(self):
        html = (self.root / "dist/skills/index.html").read_text().replace(
            '"numberOfItems": 2', '"numberOfItems": 1')
        (self.root / "dist/skills/index.html").write_text(html)
        self.assertTrue(check_dist.check(self.root))

    def test_alias_redirect_must_match_and_resolve(self):
        manifest = json.loads((self.root / "site/skills.json").read_text())
        manifest["skills"][0]["aliases"] = ["old-alpha"]
        (self.root / "site/skills.json").write_text(json.dumps(manifest))
        self.assertTrue(check_dist.check(self.root))  # _redirects is still empty
        (self.root / "dist/_redirects").write_text(skilllib.redirects(manifest))
        self.assertEqual(check_dist.check(self.root), [])
        self.assertIn("/old-alpha/ /alpha/ 301", skilllib.redirects(manifest))
        self.assertIn("/agent-skills/old-alpha.tar.gz /agent-skills/alpha.tar.gz 301",
                      skilllib.redirects(manifest))

    def test_llms_txt_must_match_the_manifest(self):
        text = (self.root / "dist/llms.txt").read_text(encoding="utf-8")
        self.assertIn("- [alpha](https://skillsmith.tech/alpha/): A.", text)
        self.assertIn("/plugin install caffeinity@caffeinity-skills", text)
        self.assertIn("codex plugin marketplace add arm-pz/caffeinity-skills", text)
        (self.root / "dist/llms.txt").write_text(text + "stale\n", encoding="utf-8")
        self.assertTrue(check_dist.check(self.root))

    def test_llms_full_txt_must_match_the_manifest(self):
        text = (self.root / "dist/llms-full.txt").read_text(encoding="utf-8")
        self.assertIn("### alpha", text)
        self.assertIn("- Install: `npx skills add arm-pz/alpha`", text)
        self.assertEqual(check_dist.check(self.root), [])
        (self.root / "dist/llms-full.txt").unlink()
        self.assertTrue(check_dist.check(self.root))

    def test_schemas_must_be_copied_and_valid_json(self):
        (self.root / "schemas").mkdir()
        (self.root / "schemas/workflow-graph.schema.json").write_text('{"type": "object"}', encoding="utf-8")
        self.assertTrue(check_dist.check(self.root))  # missing dist/schemas/workflow-graph.schema.json
        (self.root / "dist/schemas").mkdir()
        (self.root / "dist/schemas/workflow-graph.schema.json").write_text("{bad", encoding="utf-8")
        self.assertTrue(check_dist.check(self.root))  # invalid JSON
        (self.root / "dist/schemas/workflow-graph.schema.json").write_text('{"type": "object"}', encoding="utf-8")
        self.assertEqual(check_dist.check(self.root), [])


if __name__ == "__main__":
    unittest.main()
