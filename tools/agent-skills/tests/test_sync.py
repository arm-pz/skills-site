import copy
import json
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import discover
import gen_page
import skilllib
import sync

LICENSE = b"MIT License\nPermission is hereby granted, free of charge\n"


def skill_files(name, desc="Does a thing. Use when asked.", folder=""):
    prefix = f"{folder}/" if folder else ""
    return {f"{prefix}SKILL.md": f"---\nname: {name}\ndescription: {desc}\n---\n# {name}\n".encode(),
            "LICENSE": LICENSE, "README.md": b"# r\n"}


def entry(name, page="bespoke", order=1, **extra):
    e = {"name": name, "repo": f"arm-pz/{name}", "path": ".", "group": "writing-growth",
         "tag": "editorial", "title": name.title(), "blurb": "Hand-written.", "stats": "1",
         "install": f"npx skills add arm-pz/{name}", "page": page, "order": order}
    e.update(extra)
    return e


class FakeGitHub:
    """Stands in for gh: public repos, renames, HEAD shas and tarballs.

    A bare name is an arm-pz repo; write skill-smith/<name> for the other owner."""

    def __init__(self, repos, files, renamed=None, heads=None):
        self.repos, self.files = repos, files
        self.renamed, self.heads = renamed or {}, heads or {}

    def gh_json(self, *args):
        if args[:2] == ("repo", "list"):
            return [{"name": n.split("/")[-1], "isFork": False, "visibility": "PUBLIC", "isArchived": False,
                     "description": d} for n, d in self.repos.items()
                    if discover.slug(n).split("/")[0] == args[2]], None
        path = args[1]
        repo = self.key(path)
        if path.endswith("/commits/HEAD"):
            return {"sha": self.heads.get(repo, "a" * 40),
                    "commit": {"committer": {"date": "2026-10-24T09:00:00Z"}}}, None
        if "/git/trees/" in path:
            return {"tree": [{"path": p} for p in self.files.get(repo, {})]}, None
        if repo in self.repos:
            return {"full_name": discover.slug(repo), "private": False}, None
        if repo in self.renamed:
            new = self.renamed[repo]
            return {"full_name": new if "/" in new else f"arm-pz/{new}", "private": False}, None
        return None, "gh: Not Found (HTTP 404)"

    @staticmethod
    def key(path):
        return "/".join(path.split("/")[1:3]).removeprefix("arm-pz/")

    def install(self, test):
        originals = (sync.gh_json, discover.fetch_files, discover.gh)
        sync.gh_json = self.gh_json
        discover.fetch_files = lambda repo: self.files[repo.removeprefix("arm-pz/")]
        discover.gh = lambda *a, **k: json.dumps({"sha": self.heads.get(self.key(a[1]), "a" * 40)})
        test.addCleanup(lambda: setattr(sync, "gh_json", originals[0]))
        test.addCleanup(lambda: setattr(discover, "fetch_files", originals[1]))
        test.addCleanup(lambda: setattr(discover, "gh", originals[2]))


class SyncTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.root = Path(self.tmp.name)
        self.manifest = {
            "schema": 1, "site": skilllib.SITE,
            "groups": [{"id": g, "title": g, "descriptor": "x", "order": i}
                       for i, g in enumerate(skilllib.GROUP_IDS, 1)],
            "skills": [entry("keeper", quality={"version": None, "commit": "aaaaaaa",
                                                "updated": "2026-10-24", "notFor": []})],
            "workflows": [{"id": "build-a-skill", "number": 1, "name": "build-a-skill", "title": "Flow",
                           "slug": "flow", "summary": "Does it.", "steps": [{"skills": ["keeper"]}]}],
        }

    def run_sync(self, gh, deny=()):
        gh.install(self)
        actions = sync.plan(self.root, self.manifest, list(deny))
        notes = sync.apply(self.root, self.manifest, actions)
        return {(k, n) for k, n, _ in actions}, notes

    def names(self):
        return [s["name"] for s in self.manifest["skills"]]

    def test_in_sync_does_nothing(self):
        before = copy.deepcopy(self.manifest)
        actions, _ = self.run_sync(FakeGitHub({"keeper": "About."}, {"keeper": skill_files("keeper")}))
        self.assertEqual(actions, set())
        self.assertEqual(self.manifest, before)

    def test_new_skill_repo_is_added_with_a_generated_page(self):
        gh = FakeGitHub({"keeper": "About.", "fresh-seo": "About.", "notes-app": "About."},
                        {"keeper": skill_files("keeper"), "fresh-seo": skill_files("fresh-seo"),
                         "notes-app": {"README.md": b"x"}})
        actions, _ = self.run_sync(gh)
        self.assertEqual(actions, {("add", "fresh-seo")})
        added = self.manifest["skills"][-1]
        self.assertEqual((added["name"], added["page"], added["group"]), ("fresh-seo", "generated", "seo-search"))

    def test_empty_about_publishes_with_a_warning_and_bad_shape_is_held(self):
        gh = FakeGitHub({"keeper": "About.", "no-about": "", "two-skills": "About."},
                        {"keeper": skill_files("keeper"), "no-about": skill_files("no-about"),
                         "two-skills": {**skill_files("a", folder="a"), **skill_files("b", folder="b")}})
        actions, notes = self.run_sync(gh)
        self.assertEqual(actions, {("add", "no-about"), ("warn", "no-about"), ("hold", "two-skills")})
        self.assertEqual(sorted(self.names()), ["keeper", "no-about"])
        self.assertTrue(any("About is empty" in n for n in notes))

    def test_missing_license_still_publishes_and_says_so(self):
        files = {k: v for k, v in skill_files("bare").items() if k != "LICENSE"}
        gh = FakeGitHub({"keeper": "About.", "bare": "About."},
                        {"keeper": skill_files("keeper"), "bare": files})
        actions, notes = self.run_sync(gh)
        self.assertEqual(actions, {("add", "bare"), ("warn", "bare")})
        bare = next(s for s in self.manifest["skills"] if s["name"] == "bare")
        self.assertEqual(bare["pageSource"]["license"], "none")
        self.assertEqual(bare["quality"]["commit"], bare["pageSource"]["commit"][:7])
        self.assertIn("no license file yet", gen_page.render_page(bare, self.manifest))
        self.assertTrue(any("no LICENSE" in n for n in notes))

    def test_attention_lists_fixable_holds_but_not_structural_ones(self):
        md = sync.attention_md([("hold", "site", "clause 1: expected exactly one SKILL.md"),
                                ("hold", "odd", "clause 5: frontmatter name 'x' must equal folder"),
                                ("warn", "bare", "no LICENSE at root"), ("add", "bare", {})])
        self.assertIn("[odd]", md)
        self.assertNotIn("[bare]", md)
        self.assertNotIn("[site]", md)
        self.assertEqual(sync.attention_md([("hold", "site", "clause 1: x")]), "")

    def test_denied_repo_never_publishes(self):
        gh = FakeGitHub({"keeper": "About.", "bad-agent": "About."},
                        {"keeper": skill_files("keeper"), "bad-agent": skill_files("bad-agent")})
        actions, _ = self.run_sync(gh, deny=[{"repo": "arm-pz/bad-agent", "reason": "x"}])
        self.assertEqual(actions, set())

    def test_renamed_repo_moves_page_keeps_copy_and_redirects(self):
        (self.root / "keeper").mkdir()
        (self.root / "keeper/index.html").write_text("<title>keeper</title>")
        gh = FakeGitHub({"new-keeper": "About."}, {"new-keeper": skill_files("new-keeper")},
                        renamed={"keeper": "new-keeper"})
        actions, notes = self.run_sync(gh)
        self.assertEqual(actions, {("rename", "keeper")})
        e = self.manifest["skills"][0]
        self.assertEqual((e["name"], e["repo"], e["aliases"], e["blurb"]),
                         ("new-keeper", "arm-pz/new-keeper", ["keeper"], "Hand-written."))
        self.assertEqual(e["install"], "npx skills add arm-pz/new-keeper")
        self.assertTrue((self.root / "new-keeper/index.html").is_file())
        self.assertEqual(self.manifest["workflows"][0]["steps"][0]["skills"], ["new-keeper"])
        self.assertIn("/keeper/ /new-keeper/ 301", skilllib.redirects(self.manifest))
        self.assertTrue(any("copy may still say 'keeper'" in n for n in notes))

    def test_move_to_another_owner_is_held_and_the_rest_still_syncs(self):
        gh = FakeGitHub({"fresh": "About."}, {"fresh": skill_files("fresh")},
                        renamed={"keeper": "someone-else/keeper"})
        actions, notes = self.run_sync(gh)
        self.assertEqual(actions, {("hold", "keeper"), ("add", "fresh")})
        keeper = next(s for s in self.manifest["skills"] if s["name"] == "keeper")
        self.assertEqual(keeper["repo"], "arm-pz/keeper")
        self.assertTrue(any("moved to someone-else/keeper" in n for n in notes))

    def test_skill_smith_repo_is_added_then_refreshed_from_its_own_owner(self):
        repos = {"keeper": "About.", "skill-smith/fresh": "About."}
        files = {"keeper": skill_files("keeper"), "skill-smith/fresh": skill_files("fresh")}
        self.assertEqual(self.run_sync(FakeGitHub(repos, files))[0], {("add", "fresh")})
        fresh = self.manifest["skills"][-1]
        self.assertEqual((fresh["repo"], fresh["install"]),
                         ("skill-smith/fresh", "npx skills add skill-smith/fresh"))
        self.assertIn("https://github.com/skill-smith/fresh", gen_page.render_page(fresh, self.manifest))
        moved = FakeGitHub(repos, files, heads={"skill-smith/fresh": "b" * 40})
        self.assertEqual(self.run_sync(moved)[0], {("refresh", "fresh"), ("quality", "fresh")})
        self.assertEqual(fresh["pageSource"]["commit"], "b" * 40)
        self.assertEqual(self.run_sync(moved)[0], set())

    def test_same_name_under_both_owners_is_held_not_duplicated(self):
        gh = FakeGitHub({"keeper": "About.", "skill-smith/keeper": "About.",
                         "twin": "About.", "skill-smith/twin": "About."},
                        {n: skill_files(n.split("/")[-1])
                         for n in ("keeper", "skill-smith/keeper", "twin", "skill-smith/twin")})
        actions, _ = self.run_sync(gh)
        self.assertEqual(actions, {("hold", "skill-smith/keeper"), ("add", "twin"), ("hold", "skill-smith/twin")})
        self.assertEqual([s["repo"] for s in self.manifest["skills"]], ["arm-pz/keeper", "arm-pz/twin"])
        md = sync.attention_md([("hold", "skill-smith/keeper", "the name keeper is already used")])
        self.assertIn("(https://github.com/skill-smith/keeper)", md)

    def test_deny_matches_the_owner_it_names(self):
        gh = FakeGitHub({"keeper": "About.", "skill-smith/a": "About.", "skill-smith/b": "About."},
                        {"keeper": skill_files("keeper"), "skill-smith/a": skill_files("a"),
                         "skill-smith/b": skill_files("b")})
        actions, _ = self.run_sync(gh, deny=[{"repo": "skill-smith/a", "reason": "x"},
                                             {"repo": "arm-pz/b", "reason": "x"}])
        self.assertEqual(actions, {("add", "b")})

    def test_move_to_skill_smith_is_followed(self):
        gh = FakeGitHub({"skill-smith/keeper": "About."}, {"skill-smith/keeper": skill_files("keeper")},
                        renamed={"keeper": "skill-smith/keeper"})
        actions, _ = self.run_sync(gh)
        self.assertEqual(actions, {("rename", "keeper")})
        e = self.manifest["skills"][0]
        self.assertEqual((e["name"], e["repo"], e["install"]),
                         ("keeper", "skill-smith/keeper", "npx skills add skill-smith/keeper"))
        self.assertNotIn("aliases", e)

    def test_rename_keeps_entry_name_when_skill_folder_kept_it(self):
        self.manifest["skills"][0]["path"] = "skills/keeper"
        gh = FakeGitHub({"keeper-kit": "About."}, {"keeper-kit": skill_files("keeper", folder="skills/keeper")},
                        renamed={"keeper": "keeper-kit"})
        self.run_sync(gh)
        e = self.manifest["skills"][0]
        self.assertEqual((e["name"], e["repo"], e["path"]), ("keeper", "arm-pz/keeper-kit", "skills/keeper"))
        self.assertNotIn("aliases", e)

    def test_gone_repo_is_removed_from_entries_and_workflows(self):
        self.manifest["skills"].append(entry("other", order=2,
                                             quality=self.manifest["skills"][0]["quality"]))
        self.manifest["workflows"][0]["steps"].append({"skills": ["other"]})
        gh = FakeGitHub({"other": "About."}, {"other": skill_files("other")})
        actions, _ = self.run_sync(gh)
        self.assertEqual(actions, {("remove", "keeper")})
        self.assertEqual(self.names(), ["other"])
        self.assertEqual(self.manifest["workflows"][0]["steps"], [{"skills": ["other"]}])

    def test_unreadable_repo_stops_instead_of_removing(self):
        gh = FakeGitHub({}, {})
        gh.gh_json = (lambda *a: (None, "HTTP 502 Bad Gateway")
                      if a[0] == "api" else FakeGitHub({}, {}).gh_json(*a))
        gh.install(self)
        with self.assertRaises(SystemExit):
            sync.plan(self.root, self.manifest, [])

    def test_generated_page_is_refreshed_when_head_moves(self):
        files = skill_files("gen-skill", desc="New description. Use when asked.")
        gh = FakeGitHub({"keeper": "About.", "gen-skill": "About."},
                        {"keeper": skill_files("keeper"), "gen-skill": files}, heads={"gen-skill": "b" * 40})
        gh.install(self)
        source, _ = discover.measure("gen-skill", skill_files("gen-skill"), ".")
        self.manifest["skills"].append(entry("gen-skill", page="generated", order=2,
                                             pageSource=dict(source, commit="0" * 40)))
        actions, _ = self.run_sync(gh)
        self.assertEqual(actions, {("refresh", "gen-skill"), ("quality", "gen-skill")})
        e = self.manifest["skills"][1]
        self.assertEqual(e["quality"]["commit"], "bbbbbbb")
        self.assertEqual((e["pageSource"]["commit"], e["blurb"]), ("b" * 40, "Hand-written."))
        self.assertTrue(e["pageSource"]["description"].startswith("New description."))

    def test_quality_record_follows_head(self):
        files = {"SKILL.md": b"---\nname: keeper\nversion: 1.4.0\ndescription: Does a thing. "
                             b"Not for poems; or essays.\n---\n", "LICENSE": LICENSE}
        gh = FakeGitHub({"keeper": "About."}, {"keeper": files}, heads={"keeper": "c" * 40})
        actions, _ = self.run_sync(gh)
        self.assertEqual(actions, {("quality", "keeper")})
        self.assertEqual(self.manifest["skills"][0]["quality"],
                         {"version": "1.4.0", "commit": "ccccccc", "updated": "2026-10-24",
                          "notFor": ["poems", "essays"], "files": ["SKILL.md"]})
        self.assertEqual(self.run_sync(gh)[0], set())


if __name__ == "__main__":
    unittest.main()
