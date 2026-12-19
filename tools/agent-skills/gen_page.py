"""Render generated skill pages from site/skills.json and the shared template."""

import argparse
import difflib
import html
import json
import re
import sys
from pathlib import Path

import skilllib
from skilllib import human_date

TEMPLATE = Path(__file__).resolve().parent / "templates" / "skill-page.html"
QUALITY_START = "<!-- gen:quality:start -->"
QUALITY_END = "<!-- gen:quality:end -->"
QUALITY_CSS_START = "<!-- gen:quality-css:start -->"
QUALITY_CSS_END = "<!-- gen:quality-css:end -->"
RUN_START = "<!-- gen:run:start -->"
RUN_END = "<!-- gen:run:end -->"
RUN_LINKS_MAX = 8
# Self-contained, because hand-written pages use their own palettes and stylesheets.
# inline-block, so a centred hero centres it and a left-aligned one keeps it left.
RUN_CSS = (".runp{display:inline-block;width:100%;max-width:46rem;margin:22px 0 26px;text-align:left;vertical-align:top}"
           ".runp-k{margin:0 0 8px;font:600 12px/1.3 var(--mono,ui-monospace,SFMono-Regular,Menlo,monospace);"
           "letter-spacing:.08em;text-transform:uppercase;opacity:.72}"
           ".runp-say{display:block;margin:0;padding:14px 16px;border-radius:12px;"
           "border:1px solid color-mix(in srgb,currentColor 30%,transparent);"
           "background:color-mix(in srgb,currentColor 5%,transparent);"
           "font:500 15px/1.5 var(--mono,ui-monospace,SFMono-Regular,Menlo,monospace);"
           "white-space:normal;overflow-wrap:anywhere;user-select:all;-webkit-user-select:all}"
           ".runp-files{margin:10px 0 0;font-size:14px;line-height:1.6;opacity:.86}"
           ".runp-files a{color:inherit;text-decoration:underline;text-decoration-thickness:1px;"
           "text-underline-offset:.2em}"
           ".runp-files code{font:inherit;font-family:var(--mono,ui-monospace,monospace)}")
HEALTH_URL = "https://github.com/arm-pz/skills-site/blob/main/.github/workflows/health.yml"
AGENTS = "Claude Code, Codex, Cursor, Qoder and any agent that loads a SKILL.md"
# Hand-written pages come in a dark and a light palette; the fallbacks cover both.
QUALITY_CSS = """<style>
  .qb{--qb-line:var(--rule,var(--line,color-mix(in srgb,currentColor 14%,transparent)));--qb-dim:var(--dim,var(--muted));padding:clamp(64px,9vw,128px) 0}
  .qb h2{font-family:var(--serif);font-weight:400;font-size:clamp(34px,4.3vw,60px);line-height:1;letter-spacing:-.024em;margin:0}
  .qb-lead{color:var(--qb-dim);max-width:58ch;margin-top:18px;font-size:17px}
  .qb a{color:inherit;text-decoration:underline;text-decoration-thickness:1px;text-underline-offset:.2em}
  .qb-grid{display:grid;grid-template-columns:repeat(auto-fit,minmax(min(100%,250px),1fr));gap:0 clamp(28px,4vw,64px);margin-top:clamp(32px,4vw,56px)}
  .qb-grid>div{border-top:2px solid currentColor;padding:14px 0 30px}
  .qb dt{font-size:14px;font-weight:600;line-height:1.3;color:var(--qb-dim)}
  .qb dd{margin:8px 0 0;font-family:var(--serif);font-size:24px;line-height:1.15;letter-spacing:-.01em}
  .qb dd small{display:block;font-family:var(--sans);letter-spacing:0;color:var(--qb-dim);font-size:15px;line-height:1.5;margin-top:8px}
  .qb .qb-wide{grid-column:1/-1}
  .qb .qb-wide dd{font-family:var(--sans);font-size:17px;line-height:1.55;letter-spacing:0;max-width:78ch}
  .qb ul{list-style:none;margin:8px 0 0;padding:0}
  .qb li{padding:10px 0;border-top:1px solid var(--qb-line)}
  .qb .qb-flag{font-weight:400}
  .qb .qb-flag.fail{box-shadow:inset 0 -.14em 0 var(--ember,var(--accent))}
</style>"""
OSI = {"MIT", "Apache-2.0", "AGPL-3.0", "GPL-3.0", "MPL-2.0",
       "BSD-3-Clause", "BSD-2-Clause", "ISC", "Unlicense"}


def esc(value):
    return html.escape(str(value), quote=True)


def meta_description(text, limit=155):
    text = " ".join(text.split())
    if len(text) <= limit:
        return text
    cut = text[:limit]
    cut = cut[:cut.rfind(" ")].rstrip(" ,;:-")
    return cut + "…"


def detect_license(text):
    upper = text.upper()
    if "MIT LICENSE" in upper or "PERMISSION IS HEREBY GRANTED, FREE OF CHARGE" in upper:
        return "MIT"
    if "APACHE LICENSE" in upper and "VERSION 2.0" in upper:
        return "Apache-2.0"
    if "GNU AFFERO GENERAL PUBLIC LICENSE" in upper:
        return "AGPL-3.0"
    if "GNU GENERAL PUBLIC LICENSE" in upper and "VERSION 3" in upper:
        return "GPL-3.0"
    if "MOZILLA PUBLIC LICENSE" in upper and "2.0" in upper:
        return "MPL-2.0"
    if "BSD 3-CLAUSE" in upper:
        return "BSD-3-Clause"
    if "BSD 2-CLAUSE" in upper:
        return "BSD-2-Clause"
    if "ISC LICENSE" in upper:
        return "ISC"
    if "UNLICENSE" in upper:
        return "Unlicense"
    return "NOASSERTION"


def split_description(text):
    """Split a SKILL.md description into purpose, when, trigger phrases and not-for.

    Descriptions follow the house pattern loosely, so each part is optional and
    anything unrecognised stays in the purpose.
    """
    purpose, when, says, nots = [], "", [], []
    for sentence in re.split(r"(?<=\.)\s+(?=[A-Z])", " ".join(text.split())):
        if sentence.startswith("Use when "):
            when = sentence[len("Use when "):].rstrip(".")
        elif sentence.startswith("Trigger phrases include"):
            says = re.findall(r'"([^"]+)"', sentence)
        elif sentence.startswith("Not for "):
            body = sentence[len("Not for "):].rstrip(".")
            parts = body.split(";") if ";" in body else re.split(r"(?<=\)),\s+", body)
            nots = [re.sub(r"^(or|and)\s+", "", p.strip()) for p in parts if p.strip()]
        else:
            purpose.append(sentence)
    return " ".join(purpose), when, says, nots


def uses_html(when, says, nots):
    def block(cls, title, inner):
        return (f'    <div class="uses-col {cls}">\n      <h3>{title}</h3>\n'
                f'{inner}\n    </div>')

    def items(values):
        rows = "".join(f"<li>{esc(v[:1].upper() + v[1:])}</li>" for v in values)
        return f"      <ul>{rows}</ul>"

    cols = []
    if when:
        cols.append(block("when", "Reach for it when",
                          f'      <ul><li>{esc(when[:1].upper() + when[1:])}.</li></ul>'))
    if says:
        cols.append(block("say", "Say it like this", items(says)))
    if nots:
        cols.append(block("not", "Not for", items(nots)))
    if not cols:
        return ""
    return '    <div class="uses">\n' + "\n".join(cols) + "\n    </div>"


def related_html(entry, manifest):
    if not manifest:
        return ""
    siblings = sorted((s for s in manifest["skills"]
                       if s["group"] == entry["group"] and s["page"] != "none"
                       and s["name"] != entry["name"]),
                      key=lambda s: s["order"])[:3]
    if not siblings:
        return ""
    group = next(g["title"] for g in manifest["groups"] if g["id"] == entry["group"])
    rows = "\n".join(
        f'      <li><a href="/{esc(s["name"])}/"><strong>{esc(s["title"])}</strong>'
        f'<span>{esc(s["blurb"])}</span></a></li>' for s in siblings)
    return (f'    <h2 id="more-h">More in {esc(group)}</h2>\n'
            f'    <ul class="related">\n{rows}\n    </ul>')


def health_html(entry, health):
    if entry.get("kind") == "mod":
        return ("Not covered", "The nightly check reads SKILL.md files, and a mod has none.")
    result = health.get(entry["name"])
    if result is None:
        return ("Not checked yet", "It joins the nightly check after its first run.")
    fails, warns = len(result.get("fail", [])), len(result.get("warn", []))
    if fails:
        return (f'<span class="qb-flag fail">{fails} failing</span>',
                "Fails at least one structural check; the fix is tracked in the health issue.")
    if warns:
        return ("Passing", f"{warns} warning{'s' if warns != 1 else ''}, no failures.")
    return ("Passing", "No failures or warnings.")


def run_details(run):
    evidence = run["evidence"]
    external = ' target="_blank" rel="noopener"' if evidence.startswith("https://") else ""
    return (f'{esc(human_date(run["date"]))}, on {esc(run["target"])}'
            f'<small>{esc(run["result"])} <a href="{esc(evidence)}"{external}>See the run</a></small>')


def quality_html(entry, health=None):
    """The quality block every skill page carries, generated and hand-written alike."""
    quality = entry.get("quality") or {}
    source = entry.get("pageSource") or {}
    mod = entry.get("kind") == "mod"
    commit = quality.get("commit") or source.get("commit", "")[:7]
    version = quality.get("version")
    repo_url = f"https://github.com/{entry['repo']}"
    if version:
        version_dd = f"{esc(version)}<small>commit {esc(commit)}</small>" if commit else esc(version)
    elif commit:
        version_dd = f"Unversioned<small>commit {esc(commit)}</small>"
    else:
        version_dd = "Not recorded yet"
    updated = quality.get("updated")
    updated_dd = (f'<a href="{esc(repo_url)}/commits" target="_blank" rel="noopener">'
                  f"{esc(human_date(updated))}</a><small>last commit to the repo</small>"
                  if updated else "Not recorded yet")
    agents_dd = ("Claude Code<small>installed as a plugin; it runs hooks with your permissions</small>"
                 if mod else f"{esc(AGENTS)}<small>plain text; no API keys</small>")
    state, note = health_html(entry, health or {})
    check_dd = f'{state}<small>{esc(note)} <a href="{HEALTH_URL}" target="_blank" rel="noopener">How it is checked</a></small>'
    tested = entry.get("tested")
    latest_run = entry.get("latestRun")
    if latest_run:
        tested_dd = f'<strong>{esc(latest_run["verdict"])}</strong> · ' + run_details(latest_run)
    elif tested:
        tested_dd = run_details(tested)
    else:
        tested_dd = "No public run yet<small>Runs are published only with their evidence.</small>"
    if "notFor" in quality:
        nots = quality["notFor"]
    else:
        nots = split_description(source.get("description", ""))[3]
    if nots:
        limits_dd = "Not built for:<ul>" + "".join(f"<li>{esc(n[:1].upper() + n[1:])}</li>" for n in nots) + "</ul>"
    else:
        limits_dd = "None stated in its description. Read the source before relying on it."
    rows = [("Version", version_dd), ("Updated", updated_dd), ("Works in", agents_dd),
            ("Nightly check", check_dd), ("Last real-world run", tested_dd)]
    if latest_run and tested and latest_run["evidence"] != tested["evidence"]:
        rows.append(("Passing example", run_details(tested)))
    pairs = "".join(
        f'\n      <div class="qb-wide"><dt>Pairs with</dt><dd><a href="{esc(p["url"])}" target="_blank" '
        f'rel="noopener">{esc(p["name"])}</a> for {esc(p["for"])}<small>Third-party, not made by Skillsmith by Caffeinity. '
        f'{esc(p["needs"])}</small></dd></div>' for p in entry.get("pairsWith", []))
    reading = "".join(
        f'\n      <div class="qb-wide"><dt>Further reading</dt><dd><a href="{esc(r["url"])}" target="_blank" '
        f'rel="noopener">{esc(r["title"])}</a> by {esc(r["by"])}, for {esc(r["for"])}'
        f'<small>Written by someone else; Skillsmith by Caffeinity links it because it explains the problem well.</small></dd></div>'
        for r in entry.get("reading", []))
    cells = "\n".join(f"      <div><dt>{k}</dt><dd>{v}</dd></div>" for k, v in rows)
    return (f'{QUALITY_START}\n<section class="qb" aria-labelledby="qb-h">\n  <div class="wrap">\n'
            f'    <h2 id="qb-h">Know what you are installing.</h2>\n'
            f'    <p class="qb-lead">Version, date and limits are read from the repo on every sync, and the '
            f'check runs every night. Real-world runs are listed only with their evidence.</p>\n'
            f'    <dl class="qb-grid">\n{cells}\n'
            f'      <div class="qb-wide"><dt>Known limits</dt><dd>{limits_dd}</dd></div>{pairs}{reading}\n'
            f'    </dl>\n  </div>\n</section>\n{QUALITY_END}')


def quality_css():
    return f"{QUALITY_CSS_START}\n{QUALITY_CSS}\n{QUALITY_CSS_END}"


def run_html(entry):
    """The prompt-first block above the install command: what to say to an agent that will
    run the skill straight from skillsmith.tech, and the plain-text files it will read."""
    if not skilllib.runs_without_install(entry):
        return f"{RUN_START}\n{RUN_END}"
    name = esc(entry["name"])
    needed, _ = skilllib.split_run_files(skilllib.servable_files(entry))
    links = [f'<a href="/raw/{name}/{esc(p)}"><code>{esc(p)}</code></a>' for p in needed[:RUN_LINKS_MAX]]
    if len(needed) > RUN_LINKS_MAX:
        links.append(f"{len(needed) - RUN_LINKS_MAX} more listed in run.txt")
    uses = (", then " + (", ".join(links[:-1]) + " and " + links[-1] if len(links) > 1 else links[0])
            if links else "")
    return (f'{RUN_START}\n<style>{RUN_CSS}</style>\n'
            f'<div class="runp" aria-label="Run it with no install">\n'
            f'  <p class="runp-k">No install: say this to your agent</p>\n'
            f'  <code class="runp-say">{esc(skilllib.run_prompt(entry))}</code>\n'
            f'  <p class="runp-files">Any agent that can open a web page follows '
            f'<a href="/{name}/run.txt"><code>run.txt</code></a>: it reads '
            f'<a href="/raw/{name}/SKILL.md"><code>SKILL.md</code></a>{uses}. '
            f'To keep it, install it with the command below.</p>\n'
            f'</div>\n{RUN_END}')


def replace_region(text, start, end, block, label):
    i, j = text.find(start), text.find(end)
    if i < 0 or j < i:
        raise SystemExit(f"{label}: missing {start} … {end}")
    return text[:i] + block + text[j + len(end):]


def render_bespoke(entry, text, health=None):
    """A hand-written page with only its generated regions rewritten."""
    text = replace_region(text, QUALITY_CSS_START, QUALITY_CSS_END, quality_css(), entry["name"])
    # Every skill page carries the run block; a mod page may leave the markers out.
    if skilllib.runs_without_install(entry) or RUN_START in text:
        text = replace_region(text, RUN_START, RUN_END, run_html(entry), entry["name"])
    return replace_region(text, QUALITY_START, QUALITY_END, quality_html(entry, health), entry["name"])


def render_page(entry, manifest=None, health=None):
    source = entry["pageSource"]
    name = entry["name"]
    license_id = source["license"]
    osi = license_id in OSI
    unlicensed = license_id == "none"
    repo_url = f"https://github.com/{entry['repo']}"
    commit = source["commit"]
    canonical = f"{skilllib.SITE}/{name}/"
    files = source["files"]
    kb = max(1, round(source["bytes"] / 1024))
    mod = entry.get("kind") == "mod"
    noun = "Claude Code mod" if mod else "agent skill"
    page_title = entry.get("pageTitle") or (f"{entry['title']} — Claude Code mod" if mod else
                                            skilllib.skill_page_title(entry["title"]))
    purpose, when, says, nots = split_description(source["description"])
    related = related_html(entry, manifest)
    if not related:
        related = '    <h2 id="more-h" class="sr-only">Source</h2>'
    table_rows = "\n".join(
        f'        <tr><td>{esc(f["path"])}</td>'
        f'<td class="n">{f["lines"]:,}</td><td class="n bytes">{f["bytes"]:,} B</td></tr>'
        for f in files)
    ld = {
        "@context": "https://schema.org",
        "@type": "SoftwareApplication",
        "name": name,
        "alternateName": entry["title"],
        "applicationCategory": "DeveloperApplication",
        "operatingSystem": "Any",
        "url": canonical,
        "description": source["description"],
        "codeRepository": repo_url,
        "publisher": {"@type": "Organization", "name": "Caffeinity",
                      "url": "https://caffeinity.com/"},
        "author": {"@type": "Person", "name": "Abdul Rahman P Z", "url": "https://github.com/arm-pz"},
        "sameAs": [repo_url],
    }
    if not unlicensed:  # a repo with no LICENSE file declares no license
        ld["license"] = (f"https://spdx.org/licenses/{license_id}.html" if osi
                         else f"{repo_url}/blob/{commit}/LICENSE")
    version = (entry.get("quality") or {}).get("version")
    if version:  # only a version the repo actually declares
        ld["softwareVersion"] = version
    if osi:
        ld["offers"] = {"@type": "Offer", "price": "0", "priceCurrency": "USD"}
    json_ld = json.dumps(ld, indent=2, ensure_ascii=False).replace("</", "<\\/")
    tokens = {
        "PAGE_TITLE": esc(page_title),
        "META_DESCRIPTION": esc(meta_description(source["description"])),
        "OG_DESCRIPTION": esc(source["description"]),
        "CANONICAL": esc(canonical),
        "JSON_LD": json_ld,
        "NAME": esc(name),
        "SECTION": "Mods" if mod else "Skills",
        "SECTION_URL": "/mods/" if mod else "/skills/",
        "TITLE": esc(entry["title"]),
        "BLURB": esc(entry.get("blurb") or meta_description(source["description"])),
        "PURPOSE": esc(purpose or source["description"]),
        "USES": uses_html(when, says, nots),
        "RELATED": related,
        "QUALITY": quality_html(entry, health),
        "QUALITY_CSS": quality_css(),
        "INSTALL": esc(entry.get("install") or f"npx skills add {entry['repo']}"),
        "REPO_URL": esc(repo_url),
        "REPO_SLUG": esc(entry["repo"]),
        "FILE_COUNT": str(source["fileCount"]),
        "FILE_WORD": "file" if source["fileCount"] == 1 else "files",
        "LINES": f'{source["lines"]:,}',
        "KB": str(kb),
        "LICENSE_FACT": esc(f"free under {license_id}" if osi else
                            "no license file yet, so the author keeps all rights" if unlicensed
                            else "see LICENSE for terms"),
        "RUN": run_html(entry),
        "FILES_TABLE": table_rows,
        "SOURCE_PATH": esc(entry["path"]),
        "COMMIT": esc(commit[:7]),
        "NOUN": noun,
        "NOUN_SHORT": "mod" if mod else "skill",
        "FILES_INTRO": ("A mod is code that runs inside Claude Code with your permissions, so read "
                        "its hooks before you install it." if mod else
                        "A skill is plain text your agent reads, so this list is all of it."),
    }
    template = TEMPLATE.read_text(encoding="utf-8")
    for key, value in tokens.items():
        template = template.replace("{{" + key + "}}", value)
    leftover = sorted(set(re.findall(r"\{\{[A-Z_]+\}\}", template)))
    if leftover:
        raise SystemExit(f"template tokens left unreplaced: {leftover}")
    return template


def generated(manifest):
    return [s for s in manifest["skills"] if s["page"] == "generated"]


def bespoke(manifest):
    return [s for s in manifest["skills"] if s["page"] == "bespoke"]


def visible(manifest):
    return [s for s in manifest["skills"] if s["page"] != "none"]


def page_path(root, entry):
    return Path(root) / entry["name"] / "index.html"


def expected_pages(root, manifest):
    """(entry, path, expected text) for every page this script owns all or part of."""
    health = skilllib.load_health(root)
    for entry in generated(manifest):
        yield entry, page_path(root, entry), render_page(entry, manifest, health)
    for entry in bespoke(manifest):
        path = page_path(root, entry)
        if path.is_file():
            yield entry, path, render_bespoke(entry, path.read_text(encoding="utf-8"), health)


def write_pages(root, manifest):
    written = []
    for entry, path, text in list(expected_pages(root, manifest)):
        path.parent.mkdir(parents=True, exist_ok=True)
        with open(path, "w", encoding="utf-8", newline="") as fh:
            fh.write(text)
        written.append(str(path.relative_to(root)))
    return written


def check_pages(root, manifest):
    stale = []
    for entry in bespoke(manifest):
        if not page_path(root, entry).is_file():
            stale.append(entry["name"])
            print(f"{entry['name']}: bespoke page is missing")
    for entry, path, expected in expected_pages(root, manifest):
        actual = path.read_text(encoding="utf-8") if path.exists() else None
        if actual != expected:
            stale.append(entry["name"])
            if actual is not None:
                diff = difflib.unified_diff(
                    actual.splitlines(), expected.splitlines(),
                    fromfile=f"{entry['name']} (committed)",
                    tofile=f"{entry['name']} (generated)", lineterm="")
                print("\n".join(list(diff)[:40]))
    return stale


def main(argv=None):
    parser = argparse.ArgumentParser()
    mode = parser.add_mutually_exclusive_group(required=True)
    mode.add_argument("--check", action="store_true")
    mode.add_argument("--write", action="store_true")
    mode.add_argument("--list", action="store_true")
    parser.add_argument("--root", default=".")
    args = parser.parse_args(argv)
    root = Path(args.root)
    manifest = skilllib.load_manifest(root)
    skilllib.validate_manifest(manifest)
    if args.list:
        for entry in visible(manifest):
            print(entry["name"])
        return 0
    if args.check:
        stale = check_pages(root, manifest)
        if stale:
            print(f"generated pages are stale: {', '.join(stale)}", file=sys.stderr)
            return 1
        print(f"{len(generated(manifest))} generated pages and the quality blocks "
              f"on {len(bespoke(manifest))} bespoke pages are current")
        return 0
    written = write_pages(root, manifest)
    print(f"pages written: {len(written)}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
