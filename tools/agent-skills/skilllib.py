"""Shared manifest, frontmatter, shape-test and packing helpers."""

import datetime as dt
import gzip
import io
import json
import re
import tarfile
from pathlib import Path

SCHEMA = 1
SITE = "https://skillsmith.tech"
OWNER = "arm-pz"
# Accounts whose public skill repos the site lists. publish_staged.py creates new ones under skill-smith.
# On a name clash the earlier owner here wins.
OWNERS = (OWNER, "skill-smith")
# Hand-written pages served at /<name>/, beside the hub and the skill pages. /workflows/ also
# holds one generated page per workflow, and /runs/ one per skill with a test run (gen_runs.py). RESERVED are section names kept for what comes next.
STATIC_PAGES = ["pr-graph", "work", "story", "notes", "notes/web-preflight", "notes/skill-test-results", "notes/ai-skill-static-checks", "skills", "mods", "workflows", "seo", "check", "prose",
                "checks", "map", "seo-check", "resume", "list", "runs", "make",
                "privacy", "terms", "support", "mcp"]
# /raw/<skill>/ serves each skill's files as plain text for agents that run a skill without installing it.
RESERVED = STATIC_PAGES + ["agents", "subagents", "harnesses", "schemas", "raw"]
INDEX_SCHEMA = "https://schemas.agentskills.io/discovery/0.2.0/schema.json"
NAME_RE = re.compile(r"^[a-z0-9-]{1,64}$")
GROUP_IDS = ("start-here", "writing-growth", "career", "thinking-learning", "skill-authoring",
             "publish-discover", "ship-checks", "seo-search", "outbound")
TAGS = ("editorial", "seo", "discovery", "career", "learning", "arena",
        "decisions", "authoring", "release", "performance", "outbound",
        "routing", "build", "content", "research", "publishing")
PAGE_KINDS = ("bespoke", "generated", "none")
# A mod is a Claude Code plugin with no SKILL.md: it gets a page but no archive.
KINDS = ("skill", "mod")
REPO_META = {"README.md", "LICENSE", "LICENSE.md", "CHANGELOG.md", "CONTRIBUTING.md",
             # working files other skills leave at a repo root (findable, copier); never installed
             "discovery-kit.md", ".copier-answers.yml"}
REPO_META_DIRS = {".claude-plugin", ".github", ".git", "tests", "discovery"}


class ManifestError(ValueError):
    pass


def _req(cond, message):
    if not cond:
        raise ManifestError(message)


def valid_date(value):
    """A real calendar date, so a typo is caught here and not by human_date's month index."""
    if not isinstance(value, str):
        return False
    try:
        dt.date.fromisoformat(value)
    except ValueError:
        return False
    return len(value) == 10


def listed_owner(repo):
    """Whether an owner/name repo belongs to an account the site publishes from."""
    return str(repo).split("/", 1)[0].lower() in {o.lower() for o in OWNERS}


def valid_name(name):
    return (isinstance(name, str) and bool(NAME_RE.match(name))
            and not name.startswith("-") and not name.endswith("-") and "--" not in name)


def archived(manifest):
    """Entries packed as skill archives and listed in the discovery index."""
    return [s for s in manifest["skills"] if s.get("kind", "skill") == "skill"]


def load_manifest(root):
    return json.loads((Path(root) / "site" / "skills.json").read_text(encoding="utf-8"))


def load_deny(root):
    path = Path(root) / "site" / "deny.json"
    return json.loads(path.read_text(encoding="utf-8")) if path.exists() else []


def check_pairs(pairs, owner):
    """A third-party tool an entry or workflow pairs with: named, linked, and honest about its cost."""
    if pairs is None:
        return
    _req(isinstance(pairs, list) and pairs, f"{owner}: pairsWith must be a non-empty list")
    for pair in pairs:
        _req(isinstance(pair, dict), f"{owner}: each pairsWith entry must be an object")
        for key in ("name", "url", "for", "needs"):
            _req(isinstance(pair.get(key), str) and pair[key].strip(), f"{owner}: pairsWith.{key} required")
        _req(pair["url"].startswith("https://"), f"{owner}: pairsWith.url must be https")


def check_reading(reading, owner):
    """An article by someone else that explains the problem a skill works on: titled, linked, credited."""
    if reading is None:
        return
    _req(isinstance(reading, list) and reading, f"{owner}: reading must be a non-empty list")
    for item in reading:
        _req(isinstance(item, dict), f"{owner}: each reading entry must be an object")
        for key in ("title", "url", "by", "for"):
            _req(isinstance(item.get(key), str) and item[key].strip(), f"{owner}: reading.{key} required")
        _req(item["url"].startswith("https://"), f"{owner}: reading.url must be https")


def validate_manifest(data):
    _req(isinstance(data, dict), "manifest must be an object")
    _req(data.get("schema") == SCHEMA, f"schema must be {SCHEMA}")
    _req(data.get("site") == SITE, f"site must be {SITE}")
    groups = data.get("groups")
    _req(isinstance(groups, list) and groups, "groups must be a non-empty list")
    gids, gorders = set(), set()
    for g in groups:
        _req(isinstance(g, dict), "group must be an object")
        _req(g.get("id") in GROUP_IDS, f"unknown group id {g.get('id')!r}")
        _req(g["id"] not in gids, f"duplicate group id {g['id']!r}")
        gids.add(g["id"])
        _req(isinstance(g.get("title"), str) and g["title"].strip(), f"group {g['id']} needs a title")
        _req(isinstance(g.get("descriptor"), str) and g["descriptor"].strip(),
             f"group {g['id']} needs a descriptor")
        _req(isinstance(g.get("order"), int) and g["order"] not in gorders,
             f"group {g['id']} needs a unique integer order")
        gorders.add(g["order"])

    skills = data.get("skills")
    _req(isinstance(skills, list) and skills, "skills must be a non-empty list")
    names, orders = set(), set()
    for s in skills:
        _req(isinstance(s, dict), "skill must be an object")
        name = s.get("name")
        _req(valid_name(name), f"bad skill name {name!r}")
        _req(name not in names, f"duplicate skill name {name!r}")
        _req(name not in RESERVED, f"skill name {name!r} is taken by a site section")
        names.add(name)
        _req(s.get("group") in gids, f"{name}: unknown group {s.get('group')!r}")
        _req(s.get("tag") in TAGS, f"{name}: unknown tag {s.get('tag')!r}")
        _req(isinstance(s.get("title"), str) and s["title"].strip(), f"{name}: title required")
        _req(isinstance(s.get("order"), int) and s["order"] not in orders,
             f"{name}: order must be a unique integer")
        orders.add(s["order"])
        page = s.get("page")
        _req(page in PAGE_KINDS, f"{name}: page must be one of {PAGE_KINDS}")
        kind = s.get("kind", "skill")
        _req(kind in KINDS, f"{name}: kind must be one of {KINDS}")
        if kind == "mod":
            _req(s.get("repo") is not None, f"{name}: a mod needs a repo")
            _req(page in ("bespoke", "generated"), f"{name}: a mod page must be bespoke or generated")
        if "pageRedirect" in s:
            _req(page == "none", f"{name}: pageRedirect is only for entries without a page")
            _req(isinstance(s["pageRedirect"], str) and s["pageRedirect"].startswith("/"),
                 f"{name}: pageRedirect must be a site path")  # check_dist verifies the page exists
        if page != "none":
            _req(isinstance(s.get("blurb"), str) and s["blurb"].strip(),
                 f"{name}: blurb required when page is not none")
            _req(isinstance(s.get("stats"), str) and s["stats"].strip(),
                 f"{name}: stats required when page is not none")

        repo = s.get("repo")
        if repo is None:
            _req(page != "generated", f"{name}: legacy entries cannot be generated")
            legacy = s.get("legacy")
            _req(isinstance(legacy, dict), f"{name}: legacy entries need legacy")
            _req(isinstance(legacy.get("archive"), str) and legacy["archive"],
                 f"{name}: legacy.archive required")
            _req(isinstance(legacy.get("sha256"), str)
                 and re.fullmatch(r"[a-f0-9]{64}", legacy["sha256"]),
                 f"{name}: legacy.sha256 must be 64 lowercase hex")
            _req(isinstance(legacy.get("description"), str) and legacy["description"].strip(),
                 f"{name}: legacy.description required")
            _req(s.get("path") is None, f"{name}: legacy entries must have path null")
        elif repo in {f"{o}/{name}" for o in OWNERS}:
            _req(s.get("path") in (".", name, f"skills/{name}"),
                 f"{name}: path must be '.', '{name}' or 'skills/{name}'")
        else:
            # A skill or mod bundled inside another repo, such as a marketplace plugin.
            _req(re.fullmatch(r"[A-Za-z0-9-]+/[A-Za-z0-9._-]+", str(repo)) and listed_owner(repo),
                 f"{name}: repo must belong to {' or '.join(OWNERS)}")
            if kind == "mod":
                _req(str(s.get("path", "")).rstrip("/").split("/")[-1] == name,
                     f"{name}: a mod in another repo needs a path ending in '/{name}'")
            else:
                _req(str(s.get("path", "")).endswith(f"skills/{name}"),
                     f"{name}: a skill in another repo needs a path ending in 'skills/{name}'")

        quality = s.get("quality")
        if quality is not None:
            _req(isinstance(quality, dict), f"{name}: quality must be an object")
            _req(quality.get("version") is None or isinstance(quality["version"], str),
                 f"{name}: quality.version must be a string or null")
            _req(isinstance(quality.get("commit"), str) and re.fullmatch(r"[a-f0-9]{7}", quality["commit"]),
                 f"{name}: quality.commit must be 7 lowercase hex")
            _req(valid_date(quality.get("updated")),
                 f"{name}: quality.updated must be a real date as YYYY-MM-DD")
            _req(isinstance(quality.get("notFor"), list)
                 and all(isinstance(n, str) for n in quality["notFor"]),
                 f"{name}: quality.notFor must be a list of strings")
            _req(quality.get("files") is None
                 or (isinstance(quality["files"], list) and all(isinstance(f, str) and f for f in quality["files"])),
                 f"{name}: quality.files must be a list of paths")
        if s.get("runExample") is not None:
            _req(isinstance(s["runExample"], str) and s["runExample"].strip()
                 and "\n" not in s["runExample"],
                 f"{name}: runExample must be one line of text")
        if s.get("featured") is not None:
            _req(s["featured"] in (1, 2, 3), f"{name}: featured must be 1, 2 or 3")
            _req(s.get("tested") is not None, f"{name}: a featured skill needs a tested run")
        check_pairs(s.get("pairsWith"), name)
        check_reading(s.get("reading"), name)
        for field in ("tested", "latestRun"):
            run = s.get(field)
            if run is None:
                continue
            _req(isinstance(run, dict), f"{name}: {field} must be an object")
            _req(valid_date(run.get("date")),
                 f"{name}: {field}.date must be a real date as YYYY-MM-DD")
            for key in ("target", "result", "evidence"):
                _req(isinstance(run.get(key), str) and run[key].strip(),
                     f"{name}: {field}.{key} required")
            _req(run["evidence"].startswith(("/", "https://")),
                 f"{name}: {field}.evidence must be a site path or https URL")
            if field == "latestRun":
                _req(run.get("verdict") in ("PASS", "PARTIAL", "FAIL"),
                     f"{name}: latestRun.verdict must be PASS, PARTIAL or FAIL")

        if page == "generated":
            src = s.get("pageSource")
            _req(isinstance(src, dict), f"{name}: generated pages need pageSource")
            _req(isinstance(src.get("description"), str) and src["description"].strip(),
                 f"{name}: pageSource.description required")
            files = src.get("files")
            _req(isinstance(files, list) and files, f"{name}: pageSource.files must be non-empty")
            for f in files:
                _req(isinstance(f, dict) and isinstance(f.get("path"), str)
                     and isinstance(f.get("lines"), int) and isinstance(f.get("bytes"), int),
                     f"{name}: each pageSource file needs path, lines, bytes")
            _req(src.get("fileCount") == len(files),
                 f"{name}: pageSource.fileCount must equal len(files)")
            _req(src.get("lines") == sum(f["lines"] for f in files),
                 f"{name}: pageSource.lines must equal the sum of file lines")
            _req(isinstance(src.get("bytes"), int) and src["bytes"] > 0,
                 f"{name}: pageSource.bytes must be the archive size")
            _req(isinstance(src.get("license"), str) and src["license"],
                 f"{name}: pageSource.license required")
            _req(isinstance(src.get("commit"), str) and re.fullmatch(r"[0-9a-f]{40}", src["commit"]),
                 f"{name}: pageSource.commit must be 40 lowercase hex")
            _req(isinstance(src.get("sha256"), str) and re.fullmatch(r"[a-f0-9]{64}", src["sha256"]),
                 f"{name}: pageSource.sha256 must be 64 lowercase hex")
        else:
            _req("pageSource" not in s, f"{name}: pageSource is only for generated pages")

    for s in skills:
        aliases = s.get("aliases", [])
        _req(isinstance(aliases, list) and all(valid_name(a) for a in aliases),
             f"{s['name']}: aliases must be a list of skill names")
        for alias in aliases:
            _req(alias not in names, f"{s['name']}: alias {alias!r} is also a live skill name")

    spots = [s["featured"] for s in skills if s.get("featured") is not None]
    _req(len(spots) == len(set(spots)), "two skills share a featured spot")
    paged = {s["name"] for s in skills if s.get("page") != "none"}
    flows = data.get("workflows", [])
    _req(isinstance(flows, list), "workflows must be a list")
    seen = set()
    numbers = set()
    slugs = set()
    for f in flows:
        # A workflow has an id slug ("grow-search-traffic"), its number and name ("Workflow 4 · grow-search-traffic").
        _req(isinstance(f, dict) and re.fullmatch(r"[a-z0-9]+(?:-[a-z0-9]+)*", str(f.get("id"))),
             "workflow id must be a lowercase slug such as grow-search-traffic")
        _req(f["id"] not in seen, f"duplicate workflow {f['id']}")
        seen.add(f["id"])
        _req(isinstance(f.get("number"), int) and f["number"] > 0 and f["number"] not in numbers,
             f"{f['id']}: number must be a unique positive integer")
        numbers.add(f["number"])
        _req(isinstance(f.get("name"), str) and f["name"].strip(), f"{f['id']}: name required")
        _req(isinstance(f.get("title"), str) and f["title"].strip(), f"{f['id']}: title required")
        # The slug names the outcome and gives the workflow its page at /workflows/<slug>/.
        _req(re.fullmatch(r"[a-z0-9]+(?:-[a-z0-9]+)*", str(f.get("slug"))),
             f"{f['id']}: slug must be a lowercase slug such as land-a-job")
        _req(f["slug"] not in slugs, f"{f['id']}: duplicate slug {f['slug']!r}")
        slugs.add(f["slug"])
        # aliases are the workflow's old slugs; _redirects sends /workflows/<alias>/ to its page.
        aliases = f.get("aliases", [])
        _req(isinstance(aliases, list) and all(re.fullmatch(r"[a-z0-9]+(?:-[a-z0-9]+)*", str(a)) for a in aliases),
             f"{f['id']}: aliases must be a list of old slugs")
        for a in aliases:
            _req(a not in slugs, f"{f['id']}: alias {a!r} is already a workflow slug")
            slugs.add(a)
        _req(isinstance(f.get("summary"), str) and f["summary"].strip(), f"{f['id']}: summary required")
        # lead puts one workflow first, and open, on the homepage menu; its number does not change.
        _req(f.get("lead") in (None, True), f"{f['id']}: lead must be true or left out")
        check_pairs(f.get("pairsWith"), f["id"])
        steps = f.get("steps")
        _req(isinstance(steps, list) and steps, f"{f['id']}: steps must be a non-empty list")
        for st in steps:
            step_names = st.get("skills") if isinstance(st, dict) else None
            _req(isinstance(step_names, list) and step_names, f"{f['id']}: each step needs skills")
            for n in step_names:
                _req(n in paged, f"{f['id']}: step skill {n!r} has no page on the site")
    _req(sum(1 for f in flows if f.get("lead")) <= 1, "only one workflow can lead the homepage")
    return data


def parse_frontmatter(text):
    match = re.match(r"^---\r?\n(.*?)\r?\n---(?:\r?\n|$)", text, re.S)
    return _parse_mapping(match.group(1)) if match else {}


def frontmatter_version(text):
    """A SKILL.md version: top-level `version:` first, else the one under `metadata:`."""
    match = re.match(r"^---\r?\n(.*?)\r?\n---(?:\r?\n|$)", text, re.S)
    if not match:
        return None
    block = match.group(1)
    found = (re.search(r"^version:[ \t]*[\"']?([^\"'\s]+)", block, re.M)
             or re.search(r"^metadata:[ \t]*\r?\n(?:[ \t]+.*\r?\n)*?[ \t]+version:[ \t]*[\"']?([^\"'\s]+)",
                          block, re.M))
    return found.group(1) if found else None


def load_health(root):
    """Per-skill results of the nightly check, keyed by skill name; empty before its first run."""
    path = Path(root) / "site" / "health.json"
    if not path.is_file():
        return {}
    with open(path, encoding="utf-8") as fh:
        return json.load(fh).get("skills", {})


def _parse_mapping(block):
    fields = {}
    lines = block.split("\n")
    i = 0
    while i < len(lines):
        line = lines[i].rstrip("\r")
        if not line.strip() or line.lstrip().startswith("#"):
            i += 1
            continue
        if line.startswith((" ", "\t")):
            i += 1
            continue
        kv = re.match(r"^([A-Za-z0-9_-]+):(?:[ \t]*(.*))?$", line)
        if not kv:
            raise ManifestError(f"unparseable frontmatter line: {line!r}")
        key, rest = kv.group(1), (kv.group(2) or "")
        if rest in (">", ">-", "|", "|-", ">+", "|+"):
            style, chomp = rest[0], rest[1:]
            body = []
            i += 1
            while i < len(lines):
                nxt = lines[i].rstrip("\r")
                if nxt.strip() and not nxt.startswith((" ", "\t")):
                    break
                body.append(nxt)
                i += 1
            fields[key] = _block_scalar(body, style, chomp)
            continue
        value = rest.strip()
        if len(value) >= 2 and value[0] == value[-1] and value[0] in "\"'":
            value = value[1:-1]
        fields[key] = value
        i += 1
    return fields


def _block_scalar(body, style, chomp):
    indents = [len(b) - len(b.lstrip(" ")) for b in body if b.strip()]
    indent = min(indents) if indents else 0
    body = [b[indent:] if b.strip() else "" for b in body]
    if style == "|":
        value = "\n".join(body)
    else:
        parts = []
        for b in body:
            if not b:
                parts.append("\n")
            elif parts and not parts[-1].endswith("\n"):
                parts.append(" " + b)
            else:
                parts.append(b)
        value = "".join(parts)
    return value.strip("\n") if chomp == "-" else value.rstrip("\n")


def has_license(files):
    return any(name in files for name in ("LICENSE", "LICENSE.md", "LICENSE.txt"))


def shape_warnings(files):
    """What a person may want to fix, but that never keeps a skill off the site."""
    return [] if has_license(files) else ["no LICENSE at root; the page says no license file yet"]


def shape_failures(repo, files, denied=frozenset(), is_fork=False, owner=OWNER):
    fails = []
    paths = set(files)
    layouts = (f"{repo}/SKILL.md", "SKILL.md", f"skills/{repo}/SKILL.md")
    all_skill_md = [p for p in paths if p == "SKILL.md" or p.endswith("/SKILL.md")]
    sk = next((p for p in layouts if p in paths), None)
    if len(all_skill_md) != 1 or sk is None:
        fails.append("clause 1: expected exactly one SKILL.md at SKILL.md, "
                     "<repo>/SKILL.md or skills/<repo>/SKILL.md")
    # Clause 2 (a LICENSE at root) used to hold a repo back, so a skill published without one
    # never reached the site and nobody was told. A missing LICENSE is now shown on the page
    # instead (license "none"); see shape_warnings.
    if "README.md" not in paths:
        fails.append("clause 3: no README.md at root")

    plugin = files.get(".claude-plugin/plugin.json")
    if plugin is not None:
        try:
            data = json.loads(plugin.decode("utf-8"))
        except (UnicodeDecodeError, json.JSONDecodeError):
            fails.append("clause 4: .claude-plugin/plugin.json is not JSON")
        else:
            skills = data.get("skills") if isinstance(data, dict) else None
            if skills is not None:
                if isinstance(skills, str):
                    skills = [skills]
                if not isinstance(skills, list) or not all(isinstance(x, str) for x in skills):
                    fails.append("clause 4: plugin.json skills must be a string or list of strings")
                else:
                    for raw in skills:
                        target = raw[2:] if raw.startswith("./") else raw
                        target = target.rstrip("/")
                        if not any(p == target or p.startswith(target + "/") for p in paths):
                            fails.append(f"clause 4: plugin.json path {raw!r} does not resolve")
                        elif sk and not (sk == target or sk.startswith(target + "/")):
                            fails.append(f"clause 4: plugin.json path {raw!r} does not contain the SKILL.md")

    if sk:
        try:
            fm = parse_frontmatter(files[sk].decode("utf-8", errors="replace"))
        except ManifestError as err:
            fails.append(f"clause 5/6: {err}")
            fm = {}
        folder = repo if sk == "SKILL.md" else sk.split("/")[-2]
        name = (fm.get("name") or "").strip()
        if name != folder or name != repo:
            fails.append(f"clause 5: frontmatter name {name!r} must equal folder "
                         f"{folder!r} and repo {repo!r}")
        desc = fm.get("description")
        if not isinstance(desc, str) or not desc.strip():
            fails.append("clause 6: frontmatter description is empty")
        elif "\n" in desc or "\r" in desc:
            fails.append("clause 6: frontmatter description has a line break")
        elif len(desc) > 1024:
            fails.append(f"clause 6: description is {len(desc)} characters (max 1024)")

    if is_fork:
        fails.append("clause 7: repository is a fork")
    if repo in denied or f"{owner}/{repo}" in denied:
        fails.append("clause 8: repository is denied")
    return fails


def expand_tarball(blob):
    with tarfile.open(fileobj=io.BytesIO(blob), mode="r:gz") as tf:
        members = [m for m in tf.getmembers() if m.isfile()]
        tops = {m.name.split("/")[0] for m in members}
        prefix = ""
        if len(tops) == 1 and all("/" in m.name for m in members):
            prefix = tops.pop() + "/"
        files = {}
        for m in members:
            name = m.name[len(prefix):] if prefix else m.name
            files[name] = tf.extractfile(m).read()
    return files


def select_skill_files(files, path):
    if path == ".":
        selected = {}
        for rel, data in files.items():
            top = rel.split("/")[0]
            if top in REPO_META or top in REPO_META_DIRS:
                continue
            selected[rel] = data
        return selected
    prefix = path + "/"
    return {rel[len(prefix):]: data for rel, data in files.items() if rel.startswith(prefix)}


def pack(files):
    raw = io.BytesIO()
    with tarfile.open(fileobj=raw, mode="w") as tf:
        for name in sorted(files):
            info = tarfile.TarInfo(name)
            info.size = len(files[name])
            info.mode = 0o644
            info.uid = info.gid = 0
            info.uname = info.gname = ""
            info.mtime = 0
            tf.addfile(info, io.BytesIO(files[name]))
    gz = io.BytesIO()
    with gzip.GzipFile(fileobj=gz, mode="wb", mtime=0, compresslevel=9) as g:
        g.write(raw.getvalue())
    return gz.getvalue()


def redirects(manifest):
    """Cloudflare Pages _redirects lines sending a renamed skill's or workflow's old URLs to the new ones."""
    lines = []
    for s in sorted(manifest["skills"], key=lambda s: s["name"]):
        if s.get("pageRedirect"):  # a page-less archive whose URL people still visit
            lines.append(f"/{s['name']}/ {s['pageRedirect']} 301")
            lines.append(f"/{s['name']} {s['pageRedirect']} 301")
        for old in s.get("aliases", []):
            if s["page"] != "none":
                lines.append(f"/{old}/ /{s['name']}/ 301")
                lines.append(f"/{old} /{s['name']}/ 301")
            if s.get("kind", "skill") == "skill":
                lines.append(f"/agent-skills/{old}.tar.gz /agent-skills/{s['name']}.tar.gz 301")
    for f in sorted(manifest.get("workflows", []), key=lambda f: f["slug"]):
        for old in f.get("aliases", []):
            lines.append(f"/workflows/{old}/ /workflows/{f['slug']}/ 301")
            lines.append(f"/workflows/{old} /workflows/{f['slug']}/ 301")
    return "".join(line + "\n" for line in lines)


INSTALL = {
    "claude": ["/plugin marketplace add arm-pz/caffeinity-skills",
               "/plugin install caffeinity@caffeinity-skills"],
    "codex": ["codex plugin marketplace add arm-pz/caffeinity-skills"],
    "any": ["npx skills add arm-pz/<skill>"],
}


def count_label(cards):
    mods = sum(1 for s in cards if s.get("kind") == "mod")
    skills = len(cards) - mods
    parts = [f"{skills} skill" + ("" if skills == 1 else "s")] if skills else []
    if mods:
        parts.append(f"{mods} mod" + ("" if mods == 1 else "s"))
    return " and ".join(parts) or "0 skills"


def _llms_pages(manifest):
    order = {g["id"]: g["order"] for g in manifest["groups"]}
    return sorted((s for s in manifest["skills"] if s["page"] != "none"),
                  key=lambda s: (order[s["group"]], s["order"]))


# Key pages for /llms.txt, one line each. Section pages only: skill pages are listed below them.
LLMS_KEY_PAGES = [
    ("skills", "Skills", "every skill by job, each with a one-line install"),
    ("workflows", "Workflows", "{flows} workflows that chain skills for one outcome, step by step"),
    ("mods", "Mods", "Claude Code plugins with hooks that hold a git push or release until checks pass"),
    ("runs", "Test runs", "each skill given a real task in Claude Code and graded against a rubric: "
                          "verdict, what it missed and what it cost"),
    ("map", "Workflow Map", "describe a goal and see the matching workflow as a graph with install commands"),
    ("checks", "Free checks", "validate a SKILL.md, page HTML, prose, a resume or a lead list in the browser, no sign-up"),
    ("work", "Custom work", "custom agent skills for teams, built by Caffeinity"),
    ("mcp", "MCP connector", "public read-only remote MCP server for the catalog, with no authentication"),
    ("privacy", "Privacy", "what skillsmith.tech and the MCP connector collect, and what they do not"),
    ("terms", "Terms", "license, acceptable use and warranty for the catalog and the MCP connector"),
    ("support", "Support", "how to report a broken skill or MCP connector issue"),
]


def _llms_header(manifest, pages, full=False):
    flows = manifest.get("workflows", [])
    runs = sum(1 for s in pages if s.get("latestRun"))
    out = ["# Skillsmith by Caffeinity", "",
           "> Open agent skills for Claude Code, Codex, Cursor and any agent that reads a SKILL.md: "
           f"{count_label(pages)} mapped into {len(flows)} workflows "
           "(build a skill, get found, gate a release, grow search traffic, land a job, decide, "
           "learn, run outbound, launch a product). Free, no account and no API keys; most are MIT licensed "
           "and each page states its license. Any agent that can open a web page can run a skill with no install.", "",
           "Not affiliated with skillsmith.app, skillsmith.com, skillsmith.dev, the @skillsmith npm packages, "
           "github.com/ChristopherKahler/skillsmith, github.com/Songmu/skillsmith or any other product named "
           "SkillSmith. Skillsmith by Caffeinity "
           "lives at skillsmith.tech and installs from GitHub: arm-pz/caffeinity-skills, or arm-pz/<skill> "
           "for one skill (newer skills live under skill-smith/<skill>; each page shows its command).", ""]
    out += [f"Every section and skill in detail: {SITE}/llms-full.txt" if not full
            else f"Short version: {SITE}/llms.txt", ""]
    out += ["## Install", "",
            "- Claude Code, every skill plus twelve workflow agents: "
            + " then ".join(f"`{c}`" for c in INSTALL["claude"]),
            "- Codex: " + " ".join(f"`{c}`" for c in INSTALL["codex"])
            + ", then install caffeinity from the Plugins directory",
            "- Any agent, one skill: " + " ".join(f"`{c}`" for c in INSTALL["any"]),
            f"- Any agent that can fetch a web page, no install: {RUN_HOWTO}",
            f"- Discovery index: {SITE}/.well-known/agent-skills/index.json", "",
            "## Key Pages", "",
            f"- [Home]({SITE}/): what the skills do, grouped by outcome"]
    out += [f"- [{label}]({SITE}/{path}/): {line.format(flows=len(flows))}" for path, label, line in LLMS_KEY_PAGES]
    out += ["", "## Common Tasks", "",
            f"- \"Run <skill> from skillsmith.tech and <task>\": {RUN_HOWTO} Then do the task.",
            "- Find the skills for a goal. Ask your assistant: \"Use workflow-router: I want to <outcome>.\" "
            f"It picks a workflow and names the skills in order. Or describe the goal at {SITE}/map/",
            "- Install everything in Claude Code: " + " then ".join(f"`{c}`" for c in INSTALL["claude"]),
            "- Install one skill in any agent: `npx skills add arm-pz/<skill>`, "
            "for example `npx skills add arm-pz/tune-skill`. Newer skills install from skill-smith/<skill>; "
            "the skill's page shows the exact command",
            "- Check a SKILL.md before you publish it. Ask your assistant: \"Run tune-skill on this skill.\" "
            f"Or paste it at {SITE}/check/",
            f"- See how a skill did on a real task: {SITE}/runs/<skill>/", "",
            "## FAQ", "",
            "Q: Is Skillsmith by Caffeinity free?",
            "A: Yes. Every skill is free, with no account, no API keys and no usage quota. Most are MIT licensed; "
            "each skill page states its license.", "",
            "Q: Which agents does it work with?",
            "A: Claude Code and Codex through their plugin systems, and Cursor or any other agent that reads "
            "a SKILL.md through `npx skills add`.", "",
            "Q: What is an agent skill?",
            "A: A folder with a SKILL.md: markdown instructions with a YAML frontmatter name and description "
            "that tell the agent when to load it, plus any scripts or references it needs.", "",
            "Q: How do I install one skill?",
            "A: Copy the `npx skills add` command from the skill's page (arm-pz/<skill>, or skill-smith/<skill> for newer "
            "ones), or install the caffeinity plugin.", "",
            "Q: How is this different from an MCP skill registry?",
            "A: The skills install as files your agent reads directly. There is no server to run, "
            "no sign-in and no call limit.", "",
            "Q: How do I know a skill works?",
            f"A: {runs} of them have a public graded test run at {SITE}/runs/ showing the task, the verdict, "
            "what the skill missed and the cost.", "",
            "Q: Is anything for sale?",
            "A: No. Nothing on Skillsmith by Caffeinity is sold: no paid tier, course or API.", "",
            "Q: Who makes it?",
            "A: Abdul Rahman P Z at Caffeinity (https://caffeinity.com/), which also builds custom skills "
            f"for teams: hello@caffeinity.com, {SITE}/work/", ""]
    return out


RUN_HOWTO = (f"fetch {SITE}/<skill>/run.txt (the skill name in lowercase with hyphens, for example "
             f"{SITE}/straight-prose/run.txt) and follow it. It links SKILL.md and every reference and "
             "script the skill uses as plain text, so nothing is installed or cloned.")

# Files a skill needs at run time; tests, evals and housekeeping are listed apart in run.txt.
RUN_SKIP_DIRS = ("tests", "test", "evals", "eval", "examples-out", ".github")
RUN_SKIP_FILES = (".gitignore", ".gitattributes", "metadata.json", "publish-commands.txt")


def skill_files(entry):
    """Paths in the skill folder, as recorded at the last sync (quality.files, else pageSource)."""
    files = (entry.get("quality") or {}).get("files")
    if files is None:
        files = [f["path"] for f in (entry.get("pageSource") or {}).get("files", [])]
    return sorted(files)


BINARY_EXT = {".png", ".jpg", ".jpeg", ".gif", ".webp", ".ico", ".pdf", ".zip", ".gz", ".tgz",
              ".mp4", ".mov", ".mp3", ".wav", ".woff", ".woff2", ".ttf", ".otf", ".pyc", ".so",
              ".exe", ".dll", ".bin", ".psd", ".sqlite", ".db"}


def text_path(path):
    """A path the site serves as plain text under /raw/ (build.py also checks the bytes)."""
    parts = path.split("/")
    ext = ("." + parts[-1].rsplit(".", 1)[-1].lower()) if "." in parts[-1] else ""
    return ext not in BINARY_EXT and "__pycache__" not in parts and ".." not in parts


def servable_files(entry):
    """skill_files minus binaries and the repo-level files the archive leaves out."""
    out = []
    for path in skill_files(entry):
        top = path.split("/")[0]
        if entry.get("path", ".") == "." and (top in REPO_META or top in REPO_META_DIRS):
            continue
        if text_path(path):
            out.append(path)
    return out


def runs_without_install(entry):
    return entry.get("page") != "none" and entry.get("kind", "skill") == "skill" and entry.get("repo")


def split_run_files(paths):
    """(files the skill uses, other files), SKILL.md excluded from both."""
    needed, other = [], []
    for path in paths:
        if path == "SKILL.md":
            continue
        top = path.split("/")[0]
        name = path.rsplit("/", 1)[-1]
        test_like = (top in RUN_SKIP_DIRS or name in RUN_SKIP_FILES
                     or re.match(r"test_.*\.py$|.*_test\.py$|.*\.test\.[jt]s$", name))
        (other if test_like else needed).append(path)
    return needed, other


def raw_url(name, path, site=SITE):
    return f"{site}/raw/{name}/{path}"


def run_example(entry):
    return (entry.get("runExample") or "help me with <your task>").strip().rstrip(".")


def run_prompt(entry):
    return f"Run {entry['name']} from skillsmith.tech and {run_example(entry)}."


def runbook_txt(entry, mirrored, packed=()):
    """/<skill>/run.txt: everything an agent with only web fetch needs to run the skill.

    mirrored lists the paths actually served under /raw/<skill>/ (text files only); packed lists
    every path in the skill's archive."""
    name = entry["name"]
    quality = entry.get("quality") or {}
    needed, other = split_run_files([p for p in mirrored])
    skipped = sorted(set(packed) - set(mirrored) - {"SKILL.md"})
    version = quality.get("version")
    commit = quality.get("commit") or (entry.get("pageSource") or {}).get("commit", "")[:7]
    stamp = ", ".join(x for x in (f"version {version}" if version else "",
                                  f"commit {commit}" if commit else "") if x)
    out = [f"# {name}: run it with no install", "",
           " ".join(((entry.get("pageSource") or {}).get("description") or entry.get("blurb", "")).split()), "",
           f"Page: {SITE}/{name}/",
           f"Source: https://github.com/{entry['repo']}" + (f" ({stamp})" if stamp else ""), "",
           f"## How to run it", "",
           f"When someone says \"Run {name} from skillsmith.tech and <task>\":", "",
           f"1. Fetch SKILL.md and follow it as your instructions for the task: {raw_url(name, 'SKILL.md')}",
           "2. When SKILL.md names a file under references/, scripts/ or assets/, fetch it from the list below. "
           f"Paths in SKILL.md are relative to the skill folder, so scripts/x.py is {raw_url(name, 'scripts/x.py')}.",
           "3. Run a script only where you can execute code. If you cannot, read the script and apply its "
           "checks by hand, and tell the user which checks were done that way.",
           "4. If SKILL.md hands part of the job to another skill by name, fetch "
           f"{SITE}/<that-skill>/run.txt the same way.",
           "5. Nothing is installed or cloned, and no account or API key is needed.", "",
           f"Example: {run_prompt(entry)}", ""]
    out += ["## Files the skill uses", ""]
    out += [f"- {raw_url(name, p)}" for p in needed] or ["- none besides SKILL.md"]
    out.append("")
    if other:
        out += ["## Other files (tests and housekeeping, not needed to run it)", ""]
        out += [f"- {raw_url(name, p)}" for p in other]
        out.append("")
    if skipped:
        out += ["## Not served as text (binary)", ""]
        out += [f"- {p}: in the archive {SITE}/agent-skills/{name}.tar.gz" for p in skipped]
        out.append("")
    nots = quality.get("notFor") or []
    if nots:
        out += ["## Not for", ""] + [f"- {n}" for n in nots] + [""]
    out += ["## Optional: install it", "",
            "Not needed for the steps above. Only if you want the skill kept in your agent for later:", "",
            f"`{entry.get('install') or 'npx skills add ' + entry['repo']}`", ""]
    return "\n".join(out)


def _llms_lead(blurb):
    parts = re.findall(r".+?[.!?](?=\s|$)", " ".join(blurb.split())) or [blurb]
    lead = parts[0] if len(parts[0]) >= 40 or len(parts) == 1 else f"{parts[0]} {parts[1].strip()}"
    return lead.strip()


def llms_txt(manifest):
    """/llms.txt: what the site offers, for agents and AI search, rendered from the manifest."""
    pages = _llms_pages(manifest)
    out = _llms_header(manifest, pages)
    for g in sorted(manifest["groups"], key=lambda g: g["order"]):
        rows = [s for s in pages if s["group"] == g["id"]]
        if not rows:
            continue
        out += [f"## {g['title']}", ""]
        for s in rows:
            out.append(f"- [{s['name']}]({SITE}/{s['name']}/): {_llms_lead(s['blurb'])}")
        out.append("")
    flows = manifest.get("workflows", [])
    if flows:
        out += ["## Workflows", ""]
        for f in flows:
            steps = " -> ".join(" or ".join(st["skills"]) for st in f["steps"])
            out.append(f"- [{f['title']}]({SITE}/workflows/{f['slug']}/) ({brew_label(f)}): {steps}")
        out.append("")
    return "\n".join(out)


def llms_full_txt(manifest):
    """/llms-full.txt: llms.txt with each skill's full description, install, limits and latest
    graded run, and each workflow's summary and steps."""
    pages = _llms_pages(manifest)
    out = _llms_header(manifest, pages, full=True)
    for g in sorted(manifest["groups"], key=lambda g: g["order"]):
        rows = [s for s in pages if s["group"] == g["id"]]
        if not rows:
            continue
        out += [f"## {g['title']}", ""]
        for s in rows:
            kind = "Mod" if s.get("kind") == "mod" else "Skill"
            out += [f"### {s['name']}", "", f"{kind} page: {SITE}/{s['name']}/", "",
                    " ".join(s["blurb"].split()), "", f"- Install: `{s['install']}`"]
            if runs_without_install(s):
                out.append(f"- Run with no install: {SITE}/{s['name']}/run.txt, "
                           f"for example \"{run_prompt(s)}\"")
            not_for = s.get("quality", {}).get("notFor")
            if not_for:
                out.append("- Not for: " + "; ".join(not_for))
            run = s.get("latestRun")
            if run:
                verdict = f"{run['verdict']}, " if run.get("verdict") else ""
                out.append(f"- Latest graded run ({verdict}{run['date']}): {run['target']}. "
                           f"{' '.join(run['result'].split())} {SITE}{run['evidence']}")
            out.append("")
    flows = manifest.get("workflows", [])
    if flows:
        out += ["## Workflows", ""]
        for f in flows:
            out += [f"### {f['title']}", "", f"{brew_label(f)}: {SITE}/workflows/{f['slug']}/", "",
                    f["summary"], ""]
            for i, st in enumerate(f["steps"], 1):
                opt = " (optional)" if st.get("optional") else ""
                out.append(f"{i}. " + " or ".join(st["skills"]) + opt)
            if f.get("note"):
                out += ["", f["note"]]
            out.append("")
    return "\n".join(out)


def brew_label(flow):
    return f"Workflow {flow['number']} · {flow['name']}"


def sha256_hex(blob):
    import hashlib
    return hashlib.sha256(blob).hexdigest()


def human_date(iso):
    """2026-11-02 -> '2 Nov 2026'. Dates reach here already validated by valid_date."""
    year, month, day = iso.split("-")
    months = "Jan Feb Mar Apr May Jun Jul Aug Sep Oct Nov Dec".split()
    return f"{int(day)} {months[int(month) - 1]} {year}"


def title_case(name):
    return " ".join(word.capitalize() for word in name.split("-"))


# Search results cut titles at about 60 characters (seo-crawl flags longer
# ones), so a generated page title takes the longest suffix that still fits.
TITLE_MAX = 60
SKILL_TITLE_SUFFIXES = ("AI Agent Skill for Claude Code and Codex", "AI Agent Skill for Claude Code",
                        "Agent Skill for Claude Code", "AI Agent Skill")


def skill_page_title(title):
    for suffix in SKILL_TITLE_SUFFIXES:
        candidate = f"{title} — {suffix}"
        if len(candidate) <= TITLE_MAX:
            return candidate
    return f"{title} — {SKILL_TITLE_SUFFIXES[-1]}"


# Cloudflare's Email Address Obfuscation rewrites anything shaped like an address in page text,
# package pins such as lighthouse@13.6.0 included, unless it sits between these comments.
EMAIL_LIKE_RE = re.compile(r"[\w.+%-]+@[\w-]+(?:\.[\w-]+)+")
EMAIL_SKIP_RE = re.compile(
    r"(<!--email_off-->.*?<!--/email_off-->|<!--.*?-->"
    r"|<(script|style|title|textarea|noscript)\b.*?</\2\s*>"
    r"|<(?:[^<>\"']|\"[^\"]*\"|'[^']*')*>)", re.S | re.I)


def protect_emails(html):
    """Wrap every address-like string in page text so Cloudflare serves it as written."""
    out, pos = [], 0
    for skip in EMAIL_SKIP_RE.finditer(html):
        out.append(EMAIL_LIKE_RE.sub(r"<!--email_off-->\g<0><!--/email_off-->", html[pos:skip.start()]))
        out.append(skip.group(0))
        pos = skip.end()
    out.append(EMAIL_LIKE_RE.sub(r"<!--email_off-->\g<0><!--/email_off-->", html[pos:]))
    return "".join(out)
