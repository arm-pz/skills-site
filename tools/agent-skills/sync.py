"""Bring site/skills.json in line with what is live on GitHub, without a human merge.

    python tools/agent-skills/sync.py            # report what would change
    python tools/agent-skills/sync.py --write    # apply it, then regenerate the hub and pages

Ground truth is every public, non-fork repo of skilllib.OWNERS (arm-pz and skill-smith) that ships
one SKILL.md and passes the shape test. For each manifest entry and each such repo, sync decides one of:

  add       an eligible repo with no entry gets a generated page
  refresh   a generated page whose repo HEAD moved is re-measured; hand-written copy is kept
  quality   any page whose repo HEAD moved gets its quality record (version, date, limits) re-read
  rename    the repo answers under a new name; the entry, its page folder and the workflows follow,
            and the old name becomes an alias that _redirects sends to the new page
  remove    the repo is gone or private (the API says Not Found); the entry and a generated page go
  hold      something needs a person: an empty About, a failed shape test, a bespoke page whose
            copy may still use the old name. Reported, never guessed at.

Bespoke pages are moved on a rename but never edited. Denied repos never publish.
"""

import argparse
import json
import shutil
import subprocess
import sys
from pathlib import Path

import discover
import gen_home
import gen_page
import gen_runs
import skilllib

OWNER = discover.OWNER


def gh_json(*args):
    out = subprocess.run([discover.GH, *args], capture_output=True, text=True)
    if out.returncode != 0:
        return None, out.stderr.strip()
    try:
        return json.loads(out.stdout), None
    except json.JSONDecodeError as err:
        # Every caller branches on data is None; a zero-exit non-JSON body must not
        # escape as a traceback and skip resolve()'s "unreadable is never gone" rule.
        return None, f"gh {' '.join(args)} returned unreadable JSON: {err}"


def live_repos():
    """{owner/name: repo} for every public, non-fork repo of the accounts the site lists."""
    repos = {}
    for owner in skilllib.OWNERS:
        data, err = gh_json("repo", "list", owner, "--limit", "1000", "--json",
                            "name,isFork,visibility,isArchived,description")
        if data is None:
            raise SystemExit(f"cannot list {owner} repos: {err}")
        repos.update({f"{owner}/{r['name']}": r for r in data
                      if r["visibility"].lower() == "public" and not r["isFork"]})
    return repos


def resolve(repo):
    """('same'|'renamed'|'gone', current full name). Unreadable is an error, never 'gone'."""
    data, err = gh_json("api", f"repos/{repo}")
    if data is None:
        if "Not Found" in err or "HTTP 404" in err:
            return "gone", None
        raise SystemExit(f"cannot read {repo}: {err}")
    if data.get("private"):
        return "gone", None
    full = data["full_name"]
    return ("same" if full.lower() == repo.lower() else "renamed"), full


def has_skill_md(repo):
    """Cheap pre-check from the git tree, so non-skill repos are never downloaded."""
    data, err = gh_json("api", f"repos/{repo}/git/trees/HEAD?recursive=1")
    if data is None:
        if "Git Repository is empty" in err or "Not Found" in err:
            return False
        raise SystemExit(f"cannot read the tree of {repo}: {err}")
    return any(i["path"] == "SKILL.md" or i["path"].endswith("/SKILL.md") for i in data.get("tree", []))


def head(repo):
    """(sha, YYYY-MM-DD commit date) of the repo's default-branch HEAD."""
    data, err = gh_json("api", f"repos/{repo}/commits/HEAD")
    if data is None:
        raise SystemExit(f"cannot read HEAD of {repo}: {err}")
    date = ((data.get("commit") or {}).get("committer") or {}).get("date") or ""
    return data["sha"], date[:10]


def locate(name, files):
    sk = next((p for p in (f"{name}/SKILL.md", "SKILL.md", f"skills/{name}/SKILL.md") if p in files), None)
    if sk is None:
        found = [p for p in files if p.endswith("/SKILL.md")]
        sk = found[0] if len(found) == 1 else None
    if sk is None:
        return None
    return "." if sk == "SKILL.md" else sk[: -len("/SKILL.md")]


def drop_from_workflows(manifest, name):
    for flow in manifest.get("workflows", []):
        for step in flow["steps"]:
            step["skills"] = [n for n in step["skills"] if n != name]
        flow["steps"] = [s for s in flow["steps"] if s["skills"]]
    manifest["workflows"] = [f for f in manifest.get("workflows", []) if f["steps"]]


def rename_in_workflows(manifest, old, new):
    for flow in manifest.get("workflows", []):
        for step in flow["steps"]:
            step["skills"] = [new if n == old else n for n in step["skills"]]


def plan(root, manifest, deny):
    repos = live_repos()
    denied = {d["repo"] for d in deny}
    actions = []
    known = set()  # repos (lowercase) that already back an entry
    taken = {}     # names an entry or alias holds: {name: who holds it}; None means skip silently
    heads = {}
    for entry in manifest["skills"]:
        repo = entry.get("repo")
        if repo is None:
            taken[entry["name"]] = None  # a pinned legacy archive owns its name
            continue
        known.add(repo.lower())
        if repo not in repos:
            state, full = resolve(repo)
            if state == "gone":
                actions.append(("remove", entry["name"], f"{repo} is gone or private"))
                continue
            taken.update({n: repo for n in [entry["name"], *entry.get("aliases", [])]})
            if state == "renamed":
                known.add(full.lower())
                # The site publishes OWNERS' repos only (skilllib.validate_manifest).
                # A move to another account is the owner's call, so hold the entry
                # as it is instead of failing the whole sync on it.
                if not skilllib.listed_owner(full):
                    actions.append(("hold", entry["name"], f"moved to {full}, outside {' and '.join(skilllib.OWNERS)}; "
                                    "the entry is kept as it was until the site decides to list it"))
                    continue
                actions.append(("rename", entry["name"], full))
                continue
        taken.update({n: repo for n in [entry["name"], *entry.get("aliases", [])]})
        if repo not in heads:
            heads[repo] = head(repo)
        sha, date = heads[repo]
        if entry["page"] == "generated" and sha != entry["pageSource"]["commit"]:
            actions.append(("refresh", entry["name"], sha))
        if entry["page"] != "none" and sha[:7] != (entry.get("quality") or {}).get("commit"):
            actions.append(("quality", entry["name"], (sha, date)))
    # OWNERS order first, so on a name clash between two new repos the earlier owner is listed.
    rank = {owner: i for i, owner in enumerate(skilllib.OWNERS)}
    for full, r in sorted(repos.items(), key=lambda kv: (rank[kv[0].split("/", 1)[0]], kv[0])):
        owner, name = full.split("/", 1)
        if full.lower() in known or full in denied or (name in taken and taken[name] is None):
            continue
        if not has_skill_md(full):
            continue
        label = name if owner == OWNER else full
        if name in taken:
            actions.append(("hold", label, f"the name {name} is already used by {taken[name]}; "
                            "rename one of the two repos"))
            continue
        files = discover.fetch_files(full)
        fails = skilllib.shape_failures(name, files, denied=frozenset(denied), is_fork=r["isFork"], owner=owner)
        if fails:
            if any(p.endswith("SKILL.md") for p in files):
                actions.append(("hold", label, "; ".join(fails)))
            continue
        # An empty About and a missing LICENSE used to hold a new repo back with only a line in the
        # run summary, so a published skill could stay off the site for good. The build now falls
        # back to the SKILL.md description, and the page states a missing license; both are
        # reported as warnings so a person can still tidy them.
        for warning in skilllib.shape_warnings(files) + (
                [] if (r.get("description") or "").strip()
                else ["repository About is empty; the SKILL.md description stands in"]):
            actions.append(("warn", label, warning))
        taken[name] = full
        actions.append(("add", name, (full, files)))
    return actions


def apply(root, manifest, actions):
    by_name = {s["name"]: s for s in manifest["skills"]}
    notes = []
    fetched = {}

    def files_of(repo):
        if repo not in fetched:
            fetched[repo] = discover.fetch_files(repo)
        return fetched[repo]

    for kind, name, detail in actions:
        if kind == "remove":
            entry = by_name.pop(name)
            drop_from_workflows(manifest, name)
            if entry["page"] == "generated" and (root / name).is_dir():
                shutil.rmtree(root / name)
            elif entry["page"] == "bespoke":
                notes.append(f"{name}: bespoke page folder kept in git but no longer published")
        elif kind == "rename":
            entry = by_name.pop(name)
            new_repo = detail.split("/", 1)[1]
            files = discover.fetch_files(detail)
            path = locate(new_repo, files)
            if path is None:
                by_name[name] = entry
                notes.append(f"{name}: renamed to {detail} but its SKILL.md could not be located; held")
                continue
            # Keep the old entry name when the skill folder inside the repo kept it.
            new_name = name if path.endswith(f"skills/{name}") or path == name else new_repo
            if entry.get("install"):
                entry["install"] = entry["install"].replace(entry["repo"], detail)
            entry["repo"] = detail
            entry["path"] = path
            if new_name != name:
                entry["name"] = new_name
                entry["aliases"] = sorted(set(entry.get("aliases", [])) | {name})
                rename_in_workflows(manifest, name, new_name)
                if (root / name).is_dir() and not (root / new_name).exists():
                    (root / name).rename(root / new_name)
                if entry["page"] == "bespoke":
                    notes.append(f"{new_name}: bespoke page moved from /{name}/; its copy may still say '{name}'")
            if entry["page"] == "generated":
                try:
                    entry["pageSource"], _ = discover.measure(detail, files, path)
                except skilllib.ManifestError as err:
                    notes.append(f"{entry['name']}: renamed, but {err}; page not re-measured")
            by_name[entry["name"]] = entry
        elif kind == "refresh":
            entry = by_name[name]
            files = files_of(entry["repo"])
            path = (locate(name, files) if entry["repo"].split("/", 1)[1] == name else None) or entry["path"]
            if discover.entry_point(files, path) is None:
                notes.append(f"{name}: no SKILL.md or plugin.json at {path} any more; page not refreshed")
                continue
            try:
                source, _ = discover.measure(entry["repo"], files, path)
            except skilllib.ManifestError as err:
                notes.append(f"{name}: {err}; page not refreshed")
                continue
            entry["path"] = path
            entry["pageSource"] = source
            entry["stats"] = discover.stats_line(source)
        elif kind == "quality":
            entry = by_name[name]
            sha, date = detail
            files = files_of(entry["repo"])
            entry["quality"] = discover.quality(files, entry["path"], sha, date)
        elif kind == "add":
            repo, files = detail
            path = locate(name, files)
            try:
                source, _ = discover.measure(repo, files, path)
            except skilllib.ManifestError as err:
                notes.append(f"{name}: {err}; not added")
                continue
            group = discover.assign_group(name, source["description"])
            tag = discover.assign_tag(group, name, source["description"])
            order = max([s["order"] for s in by_name.values()] + [0]) + 1
            entry = discover.candidate_entry(name, path, group, tag, source, order,
                                             owner=repo.split("/", 1)[0])
            # Read the quality record now, so the first deploy already shows version and limits.
            sha, date = head(entry["repo"])
            entry["quality"] = discover.quality(files, path, sha, date)
            by_name[name] = entry
        elif kind == "hold":
            notes.append(f"{name}: held, {detail}")
        elif kind == "warn":
            notes.append(f"{name}: published, but {detail}")
    manifest["skills"] = sorted(by_name.values(), key=lambda s: s["order"])
    skilllib.validate_manifest(manifest)
    return notes


# Holds that say a repo is not a single-skill repo at all (a site, a monorepo, a marketplace) are
# expected and permanent, so they never raise the attention issue.
STRUCTURAL = ("clause 1:", "clause 7:", "clause 8:", "outside")


def attention_md(actions):
    rows = [(kind, name, detail) for kind, name, detail in actions
            if kind == "hold" and isinstance(detail, str)
            and not (kind == "hold" and all(any(m in part for m in STRUCTURAL)
                                              for part in detail.split("; ")))]
    if not rows:
        return ""
    lines = ["Skill repos the sync found that it keeps off skillsmith.tech until a person fixes them. "
             "Warnings about repos that did publish (no LICENSE, empty About) are in each run's summary.", "",
             "| Repo | What to fix |", "|---|---|"]
    lines += [f"| [{name}](https://github.com/{discover.slug(name)}) | {detail} |" for kind, name, detail in rows]
    lines += ["", "This issue is rewritten on every sync and closes itself when the list is empty."]
    return "\n".join(lines) + "\n"


def main(argv=None):
    parser = argparse.ArgumentParser()
    parser.add_argument("--root", default=".")
    parser.add_argument("--write", action="store_true")
    parser.add_argument("--summary", help="append a markdown summary to this file")
    parser.add_argument("--attention", help="write the holds a person can act on, "
                        "as markdown, to this file (empty when there are none)")
    args = parser.parse_args(argv)
    root = Path(args.root).resolve()
    manifest = skilllib.load_manifest(root)
    skilllib.validate_manifest(manifest)
    actions = plan(root, manifest, skilllib.load_deny(root))

    lines = [f"{kind:<8} {name:<34} {detail if isinstance(detail, str) else ''}".rstrip()
             for kind, name, detail in actions]
    print("\n".join(lines) or "in sync: nothing to change")
    notes = []
    if args.write and any(kind not in ("hold", "warn") for kind, _, _ in actions):
        notes = apply(root, manifest, actions)
        with open(root / "site" / "skills.json", "w", encoding="utf-8", newline="\n") as fh:
            json.dump(manifest, fh, indent=2, ensure_ascii=False)
            fh.write("\n")
        gen_page.main(["--write", "--root", str(root)])
        gen_home.main(["--write", "--root", str(root)])
        gen_runs.main(["--write", "--root", str(root)])
    elif args.write:
        notes = [f"{name}: held, {detail}" for kind, name, detail in actions if kind == "hold"]
    for note in notes:
        print(f"NOTE {note}")
    if args.attention:
        Path(args.attention).write_text(attention_md(actions), encoding="utf-8")
    if args.summary:
        with open(args.summary, "a", encoding="utf-8") as fh:
            fh.write("## sync\n\n" + ("\n".join(f"- `{l}`" for l in lines) or "- in sync") + "\n")
            fh.writelines(f"- note: {n}\n" for n in notes)
    return 0


if __name__ == "__main__":
    sys.exit(main())
