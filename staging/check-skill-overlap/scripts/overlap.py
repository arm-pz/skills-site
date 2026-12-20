#!/usr/bin/env python3
"""Find the existing skills closest to a candidate skill and return a verdict: new, overlaps or duplicate.

    python overlap.py build [--sources FILE] [--cache DIR]
    python overlap.py check CANDIDATE [--sources FILE] [--cache DIR] [--max-age-hours 24]
                            [--top 5] [--overlap 0.25] [--duplicate 0.55] [--ignore NAME ...]

CANDIDATE is a path to a SKILL.md or a skill folder, or "-" to read text (an idea, a draft
description, a pasted post) from stdin. `check` rebuilds the index first when it is missing or
older than --max-age-hours.

Scoring is lexical and deterministic: the mean of TF-IDF cosine and idf-weighted coverage (how much
of the candidate's vocabulary the existing skill also uses), over each skill's name (weighted twice)
and description, with stopwords removed and light stemming. No model, no API key, no cost.

Output is one JSON object on stdout. Exit code: 0 new, 10 overlaps, 20 duplicate, 1 error.
Standard library only.
"""
import argparse
import fnmatch
import json
import math
import os
import re
import subprocess
import sys
import time
import urllib.request
from collections import Counter
from pathlib import Path

HERE = Path(__file__).resolve().parent
DEFAULT_SOURCES = HERE.parent / "references" / "sources.json"
DEFAULT_CACHE = Path(os.environ.get("XDG_CACHE_HOME", Path.home() / ".cache")) / "check-skill-overlap"
EXIT = {"new": 0, "overlaps": 10, "duplicate": 20}

STOP = set("""a an and are as at be been but by can do does each either even every for from has have
how if in into is it its itself just like make makes may more most no nor not of on once one only or
other our out over own per same she should so some such than that the their them then there these
they this those through to too under until up use used uses using very was we were what when where
whether which while who whom why will with without you your yours skill skills agent agents claude
code codex cursor ai user users someone anyone ask asks asked want wants need needs whenever even
never say says said name names named run runs file files
already before anyone anybody built build exist exists existing yet similar idea ideas help please
there here something thing things also too check whether about would could repo repos""".split())


# ---------- parsing ----------

def frontmatter(text):
    """Return (name, description) from a SKILL.md's YAML frontmatter. Handles plain, quoted and
    folded/literal block values, which covers every SKILL.md the default sources ship."""
    m = re.match(r"^﻿?---\s*\n(.*?)\n---\s*(\n|$)", text, re.S)
    if not m:
        return None, None
    lines, out, i = m.group(1).split("\n"), {}, 0
    while i < len(lines):
        km = re.match(r"^([A-Za-z_][\w-]*):\s*(.*)$", lines[i])
        i += 1
        if not km:
            continue
        key, val = km.group(1), km.group(2).strip()
        if val in ("|", ">", "|-", ">-", "|+", ">+") or val == "":
            block = []
            while i < len(lines) and (lines[i].startswith((" ", "\t")) or not lines[i].strip()):
                block.append(lines[i].strip())
                i += 1
            val = " ".join(b for b in block if b)
        elif val[:1] in "\"'" and val[-1:] == val[:1] and len(val) > 1:
            val = val[1:-1]
        out[key] = val
    return out.get("name"), out.get("description")


def stem(w):
    for suf in ("ations", "ation", "ings", "ing", "ies", "ers", "er", "ed", "es", "s"):
        if len(w) > len(suf) + 3 and w.endswith(suf):
            return w[: -len(suf)] + ("y" if suf == "ies" else "")
    return w


def tokens(text):
    words = re.findall(r"[a-z0-9]+", (text or "").lower().replace("-", " "))
    return [stem(w) for w in words if w not in STOP and len(w) > 2 and not w.isdigit()]


def doc_terms(name, description):
    name_terms = tokens(name)
    return Counter(name_terms * 2 + tokens(description))


# ---------- sources ----------

def fetch(url):
    req = urllib.request.Request(url, headers={"User-Agent": "check-skill-overlap"})
    with urllib.request.urlopen(req, timeout=60) as r:
        return json.loads(r.read().decode("utf-8"))


def from_discovery(src):
    data = fetch(src["url"])
    for s in data.get("skills", []):
        yield s.get("name"), s.get("description"), s.get("url") or src["url"]


def from_skills_json(src):
    data = fetch(src["url"])
    page = src.get("page", "")
    for s in data.get("skills", []):
        desc = (s.get("pageSource") or {}).get("description") or s.get("blurb")
        yield s.get("name"), desc, page.format(name=s.get("name")) if page else s.get("repo")


def walk_skill_files(root, exclude):
    for p in sorted(Path(root).rglob("SKILL.md")):
        rel = p.relative_to(root).as_posix()
        if any(fnmatch.fnmatch(rel, g) for g in exclude):
            continue
        yield p, rel


def from_git(src, cache):
    repo = src["repo"]
    dest = cache / "repos" / repo.replace("/", "__")
    if dest.exists():
        subprocess.run(["git", "-C", str(dest), "fetch", "-q", "--depth", "1", "origin"], check=True)
        subprocess.run(["git", "-C", str(dest), "reset", "-q", "--hard", "FETCH_HEAD"], check=True)
    else:
        dest.parent.mkdir(parents=True, exist_ok=True)
        subprocess.run(["git", "clone", "-q", "--depth", "1", f"https://github.com/{repo}", str(dest)], check=True)
    for p, rel in walk_skill_files(dest, src.get("exclude", [])):
        name, desc = frontmatter(p.read_text(encoding="utf-8", errors="replace"))
        yield name or p.parent.name, desc, f"https://github.com/{repo}/blob/HEAD/{rel}"


def from_local(src):
    root = Path(os.path.expanduser(src["path"]))
    if not root.exists():
        return
    for p, rel in walk_skill_files(root, src.get("exclude", [])):
        name, desc = frontmatter(p.read_text(encoding="utf-8", errors="replace"))
        yield name or p.parent.name, desc, str(p)


def build(sources_file, cache):
    cfg = json.loads(Path(sources_file).read_text())
    entries, report = [], []
    for src in cfg["sources"]:
        kind, label = src["type"], src["label"]
        try:
            if kind == "discovery":
                rows = list(from_discovery(src))
            elif kind == "skills_json":
                rows = list(from_skills_json(src))
            elif kind == "git":
                rows = list(from_git(src, cache))
            elif kind == "local":
                rows = list(from_local(src))
            else:
                raise ValueError(f"unknown source type {kind}")
        except Exception as e:  # one dead source must not hide the others; it is reported instead
            report.append({"label": label, "ok": False, "error": str(e)[:300]})
            continue
        n = 0
        for name, desc, url in rows:
            if not name or not desc:
                continue
            entries.append({"name": name.strip(), "description": " ".join(desc.split()), "source": label, "url": url})
            n += 1
        report.append({"label": label, "ok": True, "skills": n})
    index = {"built_at": int(time.time()), "sources": report, "skills": entries}
    cache.mkdir(parents=True, exist_ok=True)
    (cache / "index.json").write_text(json.dumps(index))
    return index


# ---------- scoring ----------

def score(candidate_terms, index, ignore):
    docs = [(e, doc_terms(e["name"], e["description"])) for e in index["skills"] if e["name"] not in ignore]
    n = len(docs) + 1
    df = Counter()
    for _, t in docs:
        df.update(t.keys())
    df.update(candidate_terms.keys())
    idf = {t: math.log((n + 1) / (c + 1)) + 1 for t, c in df.items()}

    def vec(t):
        v = {k: (1 + math.log(c)) * idf[k] for k, c in t.items()}
        norm = math.sqrt(sum(x * x for x in v.values())) or 1.0
        return {k: x / norm for k, x in v.items()}

    cv = vec(candidate_terms)
    cand_weight = sum(idf[k] for k in candidate_terms) or 1.0
    best = {}
    for e, t in docs:
        dv = vec(t)
        cosine = sum(w * dv.get(k, 0.0) for k, w in cv.items())
        # Coverage: how much of the candidate's (idf-weighted) vocabulary this skill also uses.
        # Cosine alone under-scores a short idea against a long description that covers it.
        coverage = sum(idf[k] for k in candidate_terms if k in t) / cand_weight
        s = (cosine + coverage) / 2
        shared = sorted((k for k in cv if k in dv), key=lambda k: -cv[k] * dv[k])[:8]
        key = (e["name"], e["description"])  # the same skill published in two sources is one neighbour
        if key in best:
            best[key][3].append(e["source"])
            continue
        best[key] = [s, e, shared, []]
    out = sorted(best.values(), key=lambda x: -x[0])
    return out


def load_candidate(arg):
    if arg == "-":
        text = sys.stdin.read()
    else:
        p = Path(arg)
        if p.is_dir():
            p = p / "SKILL.md"
        text = p.read_text(encoding="utf-8", errors="replace")
    name, desc = frontmatter(text)
    if desc:
        return name, desc, "skill.md"
    return None, text.strip(), "text"


def check(args):
    cache = Path(args.cache)
    idx_file = cache / "index.json"
    fresh = idx_file.exists() and time.time() - json.loads(idx_file.read_text())["built_at"] < args.max_age_hours * 3600
    index = json.loads(idx_file.read_text()) if fresh else build(args.sources, cache)
    if not index["skills"]:
        raise SystemExit("index is empty: every source failed; see `build` output")

    name, desc, kind = load_candidate(args.candidate)
    if not desc:
        raise SystemExit("candidate has no text")
    ignore = set(args.ignore or [])
    terms = doc_terms(name or "", desc)
    if not terms:
        # Only stopwords: a 0.00 score would read as "new" and wave the candidate through.
        raise SystemExit("candidate has no scorable words; describe what the skill does")
    ranked = score(terms, index, ignore)

    same_name = [e for _, e, _, _ in ranked if name and e["name"] == name]
    top = ranked[: args.top]
    best = top[0][0] if top else 0.0
    if same_name or best >= args.duplicate:
        verdict = "duplicate"
    elif best >= args.overlap:
        verdict = "overlaps"
    else:
        verdict = "new"

    result = {
        "verdict": verdict,
        "reason": (f"name '{name}' already exists in {same_name[0]['source']}" if same_name else
                   f"closest score {best:.2f} vs thresholds overlap {args.overlap} / duplicate {args.duplicate}"),
        "candidate": {"name": name, "input": kind, "description": desc[:400]},
        "neighbours": [
            {"name": e["name"], "source": e["source"], "url": e["url"], "score": round(s, 3),
             "also_in": also, "shared_terms": shared, "description": e["description"][:300]}
            for s, e, shared, also in top
        ],
        "thresholds": {"overlap": args.overlap, "duplicate": args.duplicate},
        "index": {"built_at": index["built_at"], "skills": len(index["skills"]), "sources": index["sources"]},
    }
    print(json.dumps(result, indent=2))
    return EXIT[verdict]


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    sub = ap.add_subparsers(dest="cmd", required=True)
    for cmd in ("build", "check"):
        p = sub.add_parser(cmd)
        p.add_argument("--sources", default=str(DEFAULT_SOURCES))
        p.add_argument("--cache", default=str(DEFAULT_CACHE))
        if cmd == "check":
            p.add_argument("candidate")
            p.add_argument("--max-age-hours", type=float, default=24)
            p.add_argument("--top", type=int, default=5)
            p.add_argument("--overlap", type=float, default=0.25)
            p.add_argument("--duplicate", type=float, default=0.55)
            p.add_argument("--ignore", nargs="*", help="skill names to leave out, e.g. the candidate's own published copy")
    args = ap.parse_args(argv)
    try:
        if args.cmd == "build":
            index = build(args.sources, Path(args.cache))
            print(json.dumps({"skills": len(index["skills"]), "sources": index["sources"]}, indent=2))
            return 0 if index["skills"] else 1
        return check(args)
    except (SystemExit, OSError, ValueError, subprocess.CalledProcessError) as e:
        print(json.dumps({"error": str(e)}), file=sys.stderr)
        return 1


if __name__ == "__main__":
    sys.exit(main())
