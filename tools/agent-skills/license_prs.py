"""Open an MIT LICENSE pull request on every published skill repo that has no license.

    python tools/agent-skills/license_prs.py            # list the repos that would get one
    python tools/agent-skills/license_prs.py --apply    # open the pull requests

Runs from the publish workflow after each sync. The owner's skill repos are MIT unless he says
otherwise, and a repo with no LICENSE file is listed on its page as having none, which also
stops some agents' fetch tools from quoting its files. This only opens a pull request on a branch
named add-mit-license; a person merges it. It never touches a repo outside OWNER, a repo that
already has a license GitHub recognises, or one that already has that branch or an open
pull request from it.

--apply needs GH_TOKEN for a token that can write to OWNER's repos: a fine-grained token whose
resource owner is OWNER, with Contents and Pull requests (read and write) on all repositories,
saved as the repository secret LICENSE_PR_TOKEN. Without it the workflow prints the list and
opens nothing.
"""

import argparse
import base64
import datetime as dt
import json
import os
import subprocess
import sys
from pathlib import Path

import skilllib

GH = os.environ.get("GH", "gh")
OWNER = skilllib.OWNER
HOLDER = "Abdul Rahman P Z"
BRANCH = "add-mit-license"
TEMPLATE = Path(__file__).resolve().parent / "templates" / "MIT-LICENSE.txt"


def gh(*args, stdin=None):
    """(parsed JSON or None, error text or None)."""
    out = subprocess.run([GH, *args], capture_output=True, text=True, input=stdin)
    if out.returncode != 0:
        return None, (out.stderr or out.stdout).strip()
    try:
        return (json.loads(out.stdout) if out.stdout.strip() else {}), None
    except json.JSONDecodeError as err:
        return None, f"unreadable JSON: {err}"


def license_text(year=None):
    return TEMPLATE.read_text(encoding="utf-8").format(year=year or dt.date.today().year, holder=HOLDER)


def published_repos(manifest):
    """OWNER's repos that back a page on the site, one each."""
    repos = sorted({s["repo"] for s in manifest["skills"]
                    if s.get("repo") and s.get("page") != "none"
                    and s["repo"].split("/", 1)[0].lower() == OWNER.lower()})
    return [r.split("/", 1)[1] for r in repos]


def unlicensed(manifest, run=gh):
    data, err = run("repo", "list", OWNER, "--limit", "1000", "--json", "name,licenseInfo,visibility,isFork")
    if data is None:
        raise SystemExit(f"cannot list {OWNER} repos: {err}")
    live = {r["name"]: r for r in data
            if r["visibility"].lower() == "public" and not r["isFork"]}
    return [name for name in published_repos(manifest)
            if name in live and not live[name].get("licenseInfo")]


def already_offered(name, run=gh):
    pulls, _ = run("api", f"repos/{OWNER}/{name}/pulls?state=open&head={OWNER}:{BRANCH}")
    if pulls:
        return True
    ref, _ = run("api", f"repos/{OWNER}/{name}/git/ref/heads/{BRANCH}")
    return bool(ref)


def open_pr(name, text, run=gh):
    repo, err = run("api", f"repos/{OWNER}/{name}")
    if repo is None:
        return f"{name}: cannot read the repo: {err}"
    base = repo["default_branch"]
    head, err = run("api", f"repos/{OWNER}/{name}/git/ref/heads/{base}")
    if head is None:
        return f"{name}: cannot read {base}: {err}"
    steps = [
        ("api", "-X", "POST", f"repos/{OWNER}/{name}/git/refs",
         "-f", f"ref=refs/heads/{BRANCH}", "-f", f"sha={head['object']['sha']}"),
        ("api", "-X", "PUT", f"repos/{OWNER}/{name}/contents/LICENSE",
         "-f", "message=Add MIT LICENSE", "-f", f"branch={BRANCH}",
         "-f", "content=" + base64.b64encode(text.encode("utf-8")).decode("ascii")),
        ("api", "-X", "POST", f"repos/{OWNER}/{name}/pulls",
         "-f", "title=Add MIT LICENSE", "-f", f"head={BRANCH}", "-f", f"base={base}",
         "-f", "body=This repo has no LICENSE, so skillsmith.tech lists it as having none. "
               f"The owner's skill repos are MIT by default; this adds the same MIT text, held by {HOLDER}. "
               "Opened by the skills-site publish workflow; merging is up to you."),
    ]
    result = None
    for args in steps:
        result, err = run(*args)
        if result is None:
            return f"{name}: {args[3]} failed: {err}"
    return f"{name}: opened {result.get('html_url', 'a pull request')}"


def main(argv=None):
    parser = argparse.ArgumentParser()
    parser.add_argument("--root", default=".")
    parser.add_argument("--apply", action="store_true")
    parser.add_argument("--summary", help="append a markdown summary to this file")
    args = parser.parse_args(argv)
    manifest = skilllib.load_manifest(Path(args.root))
    names = unlicensed(manifest)
    lines = []
    text = license_text()
    for name in names:
        if not args.apply:
            lines.append(f"{name}: no license; would open a pull request")
        elif already_offered(name):
            lines.append(f"{name}: no license; a pull request from {BRANCH} is already there")
        else:
            lines.append(open_pr(name, text))
    print("\n".join(lines) or "every published repo has a license")
    if args.summary:
        with open(args.summary, "a", encoding="utf-8") as fh:
            fh.write("## license pull requests\n\n" + ("\n".join(f"- {l}" for l in lines) or "- none needed") + "\n")
    return 0


if __name__ == "__main__":
    sys.exit(main())
