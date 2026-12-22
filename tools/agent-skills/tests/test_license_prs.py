import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import license_prs


def manifest(*repos):
    return {"skills": [{"name": r.split("/")[1], "repo": r, "page": "generated"} for r in repos]
            + [{"name": "legacy", "repo": None, "page": "none"}]}


class Fake:
    def __init__(self, listing, offered=()):
        self.listing, self.offered, self.calls = listing, set(offered), []

    def __call__(self, *args):
        self.calls.append(args)
        if args[:2] == ("repo", "list"):
            return self.listing, None
        path = next(a for a in args if a.startswith("repos/"))
        name = path.split("/")[2]
        if "pulls?state=open" in path:
            return ([{"number": 1}] if name in self.offered else []), None
        if path.endswith(f"git/ref/heads/{license_prs.BRANCH}"):
            return None, "Not Found (HTTP 404)"
        if path == f"repos/arm-pz/{name}":
            return {"default_branch": "main"}, None
        if path.endswith("git/ref/heads/main"):
            return {"object": {"sha": "a" * 40}}, None
        if path.endswith("/pulls"):
            return {"html_url": f"https://github.com/arm-pz/{name}/pull/2"}, None
        return {}, None


def repo(name, lic=None, vis="PUBLIC", fork=False):
    return {"name": name, "licenseInfo": lic, "visibility": vis, "isFork": fork}


class LicensePrTest(unittest.TestCase):
    def test_only_published_public_unlicensed_own_repos(self):
        fake = Fake([repo("bare"), repo("mit", {"key": "mit"}), repo("hidden", vis="PRIVATE"),
                     repo("unlisted")])
        m = manifest("arm-pz/bare", "arm-pz/mit", "arm-pz/hidden", "someone/bare")
        self.assertEqual(license_prs.unlicensed(m, run=fake), ["bare"])

    def test_skips_a_repo_already_offered(self):
        self.assertTrue(license_prs.already_offered("bare", run=Fake([], offered={"bare"})))
        self.assertFalse(license_prs.already_offered("bare", run=Fake([])))

    def test_opens_branch_file_and_pull_request_but_never_merges(self):
        fake = Fake([])
        out = license_prs.open_pr("bare", license_prs.license_text(2026), run=fake)
        self.assertIn("opened https://github.com/arm-pz/bare/pull/2", out)
        writes = [a for a in fake.calls if "-X" in a]
        self.assertEqual([a[2] for a in writes], ["POST", "PUT", "POST"])
        self.assertFalse(any("merge" in " ".join(a) for a in fake.calls))

    def test_license_text_names_the_holder_and_year(self):
        text = license_prs.license_text(2027)
        self.assertTrue(text.startswith("MIT License"))
        self.assertIn("Copyright (c) 2027 Abdul Rahman P Z", text)


if __name__ == "__main__":
    unittest.main()
