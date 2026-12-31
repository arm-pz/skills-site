#!/usr/bin/env python3
"""Publish the staged skills listed in staging/publish.json as their own public repos, nobody in the loop.

    python tools/agent-skills/publish_staged.py                      # show the plan (no token needed)
    python tools/agent-skills/publish_staged.py --apply --validator <tune-skill>/scripts/check_skill.py

Runs from .github/workflows/publish-staged.yml when staging/ changes on main. For each entry in
staging/publish.json ({"name", "about", "topics"}), with a folder staging/<name>/ holding a SKILL.md
whose frontmatter name matches:

  1. run tune-skill's check_skill.py on the folder; any FAIL skips the skill
  2. skip it if <owner>/<name> already has commits (published; edit that repo from then on)
  3. create the public repo (or reuse an empty one), push the folder as its first commit
  4. set About, homepage (the skill's skillsmith.tech page) and topics
  5. ask skills-site to sync now instead of waiting for the hourly run

Folders in staging/ that publish.json does not list are never touched. Needs GH_TOKEN: a token
whose resource owner is --owner (an organization or a user), with Administration and Contents
read/write. The sync request uses DISPATCH_TOKEN (the workflow's own token) when set, because a
token owned by another organization cannot reach skills-site.
"""
import argparse
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

import skilllib

ROOT = Path(__file__).resolve().parents[2]
BASE_TOPICS = ["agent-skills", "claude-code", "claude-skills", "skill-md", "codex", "cursor"]


def frontmatter_name(text):
    m = re.match(r"^---\s*\n(.*?)\n---", text, re.S)
    if not m:
        return None
    nm = re.search(r"^name:\s*['\"]?([^'\"\n]+?)['\"]?\s*$", m.group(1), re.M)
    return nm.group(1) if nm else None


def plan(staging):
    """[(entry, problem or None)] for every entry in staging/publish.json."""
    manifest = staging / "publish.json"
    if not manifest.exists():
        return []
    out = []
    for e in json.loads(manifest.read_text())["skills"]:
        name, folder = e.get("name", ""), staging / e.get("name", "")
        skill = folder / "SKILL.md"
        if not re.fullmatch(r"[a-z0-9]+(-[a-z0-9]+)*", name):
            problem = f"name {name!r} is not lowercase-hyphenated"
        elif not skill.exists():
            problem = f"staging/{name}/SKILL.md is missing"
        elif frontmatter_name(skill.read_text(encoding="utf-8")) != name:
            problem = "SKILL.md frontmatter name does not match the entry"
        elif not e.get("about") or len(e["about"]) > 350:
            problem = "about is missing or over GitHub's 350 characters"
        else:
            problem = None
        out.append((e, problem))
    return out


def topics_for(e):
    seen = []
    for t in BASE_TOPICS + list(e.get("topics", [])):
        if t not in seen:
            seen.append(t)
    return seen[:20]


def gh(*args, data=None, ok_missing=False, token=None):
    env = dict(os.environ, GH_TOKEN=token) if token else None
    p = subprocess.run(["gh", *args], input=data, capture_output=True, text=True, env=env)
    if p.returncode:
        if ok_missing and "Not Found" in (p.stderr + p.stdout):
            return None
        raise RuntimeError(p.stderr.strip() or p.stdout.strip())
    return p.stdout


SECRET_ENV = ("GH_TOKEN", "GITHUB_TOKEN", "DISPATCH_TOKEN", "ACTIONS_RUNTIME_TOKEN", "ACTIONS_ID_TOKEN_REQUEST_TOKEN")


def validate(validator, folder):
    # The validator is code from another repo: it never sees a token.
    env = {k: v for k, v in os.environ.items() if k not in SECRET_ENV}
    p = subprocess.run([sys.executable, validator, str(folder)], capture_output=True, text=True, env=env)
    fails = [l for l in p.stdout.splitlines() if l.startswith("FAIL")]
    return fails or ([f"validator exited {p.returncode}"] if p.returncode and not fails else [])


def publish(e, folder, owner, token):
    name = e["name"]
    repo = f"{owner}/{name}"
    info = gh("api", f"repos/{repo}", ok_missing=True)
    if info is None:
        kind = json.loads(gh("api", f"users/{owner}")).get("type")
        endpoint = f"orgs/{owner}/repos" if kind == "Organization" else "user/repos"
        gh("api", endpoint, "-f", f"name={name}", "-F", "private=false", "-f", f"description={e['about']}")
    pushed = False
    if info is not None and json.loads(info).get("size", 0) > 0:
        # Has content: never push again (edits happen in that repo). Metadata below is still
        # applied, so a run that died after the push heals on the next one.
        pass
    else:
        push_folder(folder, repo, name, token)
        pushed = True
    set_metadata(e, owner, repo, name)
    return "published" if pushed else "already published; metadata refreshed"


def push_folder(folder, repo, name, token):
    with tempfile.TemporaryDirectory() as tmp:
        work = Path(tmp) / name
        shutil.copytree(folder, work, ignore=shutil.ignore_patterns("__pycache__", "*.pyc", ".DS_Store"))
        git = ["git", "-C", str(work), "-c", "user.name=skillsmith-bot",
               "-c", "user.email=skillsmith-bot@users.noreply.github.com"]
        subprocess.run(git[:3] + ["init", "-q", "-b", "main"], check=True)
        subprocess.run(git + ["add", "-A"], check=True)
        subprocess.run(git + ["commit", "-q", "-m", f"{name}: first release from skills-site staging"], check=True)
        url = f"https://x-access-token:{token}@github.com/{repo}.git"
        # A plain push: if size lagged and the repo has commits, this is rejected, never forced.
        subprocess.run(git[:3] + ["push", "-q", url, "main"], check=True, capture_output=True)


def set_metadata(e, owner, repo, name):
    patch = ["-f", f"description={e['about']}"]
    if skilllib.listed_owner(f"{owner}/{name}"):
        # skills-site's sync lists OWNERS' repos only; another owner's page would be a 404.
        patch += ["-f", f"homepage={skilllib.SITE}/{name}/"]
    gh("api", "-X", "PATCH", f"repos/{repo}", *patch)
    gh("api", "-X", "PUT", f"repos/{repo}/topics", "--input", "-", data=json.dumps({"names": topics_for(e)}))


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--apply", action="store_true")
    ap.add_argument("--validator", help="path to tune-skill's scripts/check_skill.py")
    ap.add_argument("--owner", default=os.environ.get("SKILL_REPO_OWNER", "skill-smith"))
    ap.add_argument("--staging", default=str(ROOT / "staging"))
    args = ap.parse_args(argv)
    staging = Path(args.staging)
    token = os.environ.get("GH_TOKEN", "")

    entries = plan(staging)
    if not entries:
        print("staging/publish.json lists nothing to publish")
        return 0
    if args.apply and not token:
        print("::warning::SKILL_REPO_TOKEN is not set, so nothing was published. Plan only:")
        args.apply = False

    failed, published = False, False
    for e, problem in entries:
        name = e.get("name")
        if problem and problem.endswith("is missing") and args.apply:
            info = gh("api", f"repos/{args.owner}/{name}", ok_missing=True)
            if info is not None and json.loads(info).get("size", 0) > 0:
                print(f"{name}: already published; staging folder removed (drop it from publish.json)")
                continue
        if problem:
            print(f"{name}: skipped: {problem}")
            failed = True
            continue
        fails = validate(args.validator, staging / name) if args.validator else []
        if fails:
            print(f"{name}: skipped: check_skill.py failed: " + "; ".join(fails))
            failed = True
            continue
        if not args.apply:
            print(f"{name}: would publish {args.owner}/{name} with topics {', '.join(topics_for(e))}")
            continue
        try:
            result = publish(e, staging / name, args.owner, token)
        except (RuntimeError, subprocess.CalledProcessError) as err:
            # The token must never reach the log: CalledProcessError carries the push URL.
            print(f"{name}: failed: {str(err).replace(token, '***')}")
            failed = True
            continue
        print(f"{name}: {result}")
        published |= result == "published"
    if published:
        gh("api", "-X", "POST", f"repos/{os.environ.get('GITHUB_REPOSITORY', 'arm-pz/skills-site')}/dispatches",
           "-f", "event_type=skill-updated", token=os.environ.get("DISPATCH_TOKEN") or None)
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
