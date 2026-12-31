# PROJECT.md: the caffeinity skills ecosystem

What exists, where it lives, how a skill gets from a repo to skillsmith.tech and the profile
README, and how the skills keep checking each other. Written 2026-10-23, updated 2026-10-24. When this file and a repo
disagree, the repo wins; fix this file.

## The pieces

| Repo | Role |
| --- | --- |
| `arm-pz/<skill>` (one per skill) | The skills themselves: one `SKILL.md` per repo, at `SKILL.md`, `<repo>/SKILL.md` or `skills/<repo>/SKILL.md`. Installed with `npx skills add arm-pz/<repo>`. |
| `arm-pz/skills-site` (this repo) | skillsmith.tech (formerly skills.caffeinity.com, which now redirects to it): the hub, one page per skill, both discovery indexes, archives, sitemap, and all the automation below. `site/skills.json` is the single list of what is published. |
| `arm-pz/caffeinity-skills` | Plugin marketplace for Claude Code (`.claude-plugin/marketplace.json`) and Codex (`.agents/plugins/marketplace.json`). Holds the mods (`mods/*`), `plugins/workflow-router` (the start-here router), five skills that live only here (`plugins/paper-trail`, `plugins/course-builder`, `plugins/skill-estate`, `plugins/tune-and-ship`, `plugins/agent-audit`) and `plugins/caffeinity`: every skill plus twelve workflow agents in one install, generated hourly by `scripts/build_plugin.py`. |
| `arm-pz/arm-pz` | The GitHub profile README. Its skills block is generated from `site/skills.json`. |
| `arm-pz/ship-sentinel` | A Claude Code mod (no SKILL.md) that holds `git push` and deploys until the check skills have run. Listed on the site as a mod. |
| `caffeinity-skills/mods/*` | Six more mods made with skill-to-mod (release-gate, web-preflight, security red team, performance audit, tune-skill, skill-release). Each has a generated page measured from its `.claude-plugin/plugin.json`, refreshed by the sync like any skill. Mods get pages, not archives or discovery-index entries. |
| `arm-pz/outbound-ops`, `arm-pz/prompts-to-skill-agent` | Qoder agent bundles that repackage skills listed from their own repos. Denied in `site/deny.json`, so they never publish twice. |
| `arm-pz/publish-release-gate` | Older single-skill release path (marketplace + tarball). Kept as a pinned legacy archive; superseded by this site's pipeline. |
| `arm-pz/skills-redesign` (private) | Where the manifest pipeline and redesign were built. Merged into this repo on 2026-10-23; nothing there is newer. |
| `arm-pz/skillsmith-inspo` (private) | Design references for the hub (the Intent-style layout). |
| `arm-pz/agent-skill-template` | Copier template (`copier.yml`) for a new skill repo. |

Everything else under arm-pz (apps, sites, forks) has no SKILL.md and is ignored by the pipeline.

**The skill inventory is `site/skills.json`**: name, repo, group, page kind, blurb, and the twelve
workflows. Do not copy it into other files; the hub, both indexes, the sitemap, the pages and the
profile README are all generated from it.

## How a skill goes live

```
push a public arm-pz repo with one SKILL.md and a repo About
  └─ within the hour: skills-site  publish.yml  (cron 17 * * * *)
       sync.py --write   add · refresh · rename · remove · hold
       unit tests → build → sitemap + _redirects → dist + version.json → check_dist → verify
       commit the sync to main as github-actions[bot]
       the same build writes /llms.txt (install, key pages, common tasks, FAQ, every skill) and
       /llms-full.txt (each skill's full blurb, limits and latest graded run) for agents and AI search
       commit the gated dist/ to the `deploy` branch (public/), only when the build changed
  └─ minutes later: Cloudflare Pages (Git-connected to `deploy`) pulls and serves it
       the same job waits for the live version.json to match, verifies live, and opens one
       "Deploy pending" issue only if it never does (fallback: tools/agent-skills/deploy.sh)
  └─ within the hour: arm-pz/caffeinity-skills  build-plugin.yml  (cron 27 * * * *)
       re-bundle plugins/caffeinity from every skill repo; bump its version only if content changed
  └─ within the hour: arm-pz/arm-pz  skills-readme.yml  (cron 47 * * * *)
       regenerate the <!-- skills:start --> block of the profile README from site/skills.json
```

| sync action | When | What happens |
| --- | --- | --- |
| add | public, non-fork repo passes the shape test, has an About, is not denied | entry + generated page; group and tag guessed from keywords (fix the guess in `site/skills.json` by hand; sync keeps it) |
| refresh | a generated page's repo HEAD moved | file list, stats, commit and description re-measured; blurb, title and group kept |
| quality | any page's repo HEAD moved | `quality` re-read: version (SKILL.md frontmatter or plugin.json), commit, commit date, and the description's "Not for" list |
| rename | the old repo name now redirects (findable may recommend a rename) | entry, page folder and workflows follow; the old name becomes an alias; `_redirects` 301s the old page and archive URLs |
| remove | GitHub answers Not Found, or the repo went private | entry and generated page dropped. A failed or unreadable API call stops the run instead |
| hold | empty About, failed shape test | reported in the run summary; nothing published |

Bespoke (hand-written) pages are never edited by any of this, except the region between
`<!-- gen:quality:start -->` and `<!-- gen:quality:end -->` (and its CSS between the
`gen:quality-css` markers), which `gen_page.py` rewrites on every page. After a rename the run summary
says when a bespoke page's copy may still use the old name.

### Site structure

| Path | What | Made by |
| --- | --- | --- |
| `/` | Outcome-led front door: the claim beside the workflow menu (one row per workflow, opening to its recipe), three featured skills, proof runs, install, custom work | `index.html` shell; `gen_home.py` fills its regions |
| `/skills/` | Every skill by group, with search | `skills/index.html` shell + `gen_home.py` |
| `/mods/` | Every Claude Code mod | `mods/index.html` shell + `gen_home.py` |
| `/workflows/` and `/workflows/<slug>/` | Every workflow, then one page each with its steps and one install block | `workflows/index.html` shell + `gen_home.py`; the per-workflow pages are fully generated from `templates/workflow-page.html` |
| `/work/` | Short pointer: Skillsmith is open source and has no prices or checkout; custom work is done by Caffeinity at caffeinity.com. Keep prices and payment links off this site (owner decision, 2026-11-24) | hand-written |
| `/privacy/`, `/terms/`, `/support/`, `/mcp/` | Privacy policy, terms of service, support, and public documentation for the remote MCP connector at `https://mcp.skillsmith.tech/mcp` | hand-written |
| `/check/` | Skill Check: validates a SKILL.md in the browser. `check-core.js` is a port of tune-skill's `check_skill.py`; `tests/check_parity.mjs` compares the two. GitHub's API lists the files, with jsDelivr's mirror and raw.githubusercontent.com as the route when the anonymous limit is used up (all three are in `_headers` `connect-src`) | hand-written |
| `/prose/` | Prose Check: marks stock AI writing patterns in a pasted draft, in the browser, with no network request. `prose-core.js` is a port of straight-prose's `slop_scan.py`; `tests/prose_parity.mjs` compares the two and `tests/prose_cases.mjs` runs with the unit tests | hand-written |
| `/checks/` | The hub for the free tools | hand-written |
| `/map/`, `/seo-check/`, `/resume/`, `/roast/`, `/list/` | Workflow Map (goal to workflow graph, drawn from `site/skills.json`, which `make_dist.sh` copies to `dist/map/skills.json`), SEO Check (single-page checks from seo-crawl on pasted source), Resume Check (the scriptable part of recruiter-lens), the resume roaster at `/roast/` (same checks, plus a cited pay card; `/ctc/` redirects there) and List Gate (the mailbox half of cold-email-list-gate). All run in the browser with no server; they share `assets/tool.css` and `assets/tool.js`. `tests/tools_cases.mjs` runs with the unit tests | hand-written |
| `/seo/` | The AI-driven SEO landing page (three.js keyboard) | built in [arm-pz/seopage](https://github.com/arm-pz/seopage): change it there, run `npm run build:seo`, copy `dist-seo/` over `seo/`; never edit `seo/` here |
| `/<name>/` | One page per skill or mod; item URLs stay flat whatever their type | `gen_page.py` (generated) or hand-written (bespoke) |

### Design system

One look across every page type, in two stylesheets under `assets/` (copied to `dist/assets/` by `make_dist.sh`):

| File | Used by | Holds |
| --- | --- | --- |
| `assets/site.css` | the hub shells, `/work/`, `404.html`, both templates | tokens, type scale, nav, footer, buttons, every hub component |
| `assets/skill.css` | the hand-written skill pages, loaded after their inline `<style>` | the same palette mapped onto those pages' token names (`--ink` is the ground there), plus nav, buttons, footer |
| `assets/site.js` | pages that link it | copy buttons (`data-copy`), the `/skills/` filter, the proof tabs |
| `assets/motion.js` | fetched by `site.js` | GSAP + ScrollTrigger: hero entrance, word-by-word headings, stacking flagship cards, parallax marks, the agents strip, pointer-lit cards. On `/checks/` it also runs `tools/fx/src/hub.js`: the picker card that turns toward the pointer, tool cards that play their sample result as they scroll in, the three steps that fill as you read, and a scan line on the forge floor. Skipped under `prefers-reduced-motion` |
| `assets/forge.js` | fetched by `motion.js` on `/` only | the three.js floor under the hero: a perspective dot grid that ripples out from under the agent session each time a replayed check passes (orange) or fails (red). The session itself (SKILL.md, terminal, verdict stamp) is `tools/fx/src/rig.js`: on `/` it replays the real runs from the proof section (its rest state is HTML in `index.html`); on every page that loads `site.js` it is built from that page's own content (a skill's install and files, a workflow's route, a catalogue's tested skills, the 404's real request). Hand-written skill pages keep their own heroes Needs WebGL; without it the hero keeps a CSS glow |
| `assets/stack.js` | the hand-written skill pages (generated pages get the same code through `motion.js`) | below a skill page's hero, each section is a numbered card on an espresso ground; the cards pin and stack as you scroll, and a card taller than the window scrolls through before it pins. Dependency-free; without it the cards are a plain column |

`motion.js`, `forge.js` and `stack.js` are built files: edit `tools/fx/src/`, then `cd tools/fx && npm install && npm run build`
and commit the output (both are self-hosted, so the CSP stays `script-src 'self'`). No page depends on
either: content is in the HTML and every rule in `site.css` holds without them.

Rules the pages follow: the ground is porcelain and the type espresso; a section that needs weight changes
its whole ground (`.roast`, `.ember`, `.tone`) instead of drawing a box, and those classes re-point the
tokens so anything inside follows. The brand orange is for the one action on a screen and the ember band.
Five type sizes, Newsreader for display and Instrument Sans for everything else; IBM Plex Mono only for
commands and code. Controls are pills, command blocks 10px, cards 22px. Change a colour in `assets/site.css` and
mirror it in `assets/skill.css`; do not add raw hex values to a page.

The hub shells are hand-written; only the text between `<!-- gen:NAME:start -->` and
`<!-- gen:NAME:end -->` is generated, and `gen_home.py --check` fails on drift. Section names are
reserved in `skilllib.RESERVED` (including `subagents` and `harnesses` for later), so no skill can
take one. The three homepage flagships are the entries with `featured: 1`, `2` and `3`; a featured
entry must have a `tested` run.

Naming: the site is **Skillsmith by Caffeinity**, made by **Caffeinity**. Headers, titles and `og:site_name` say
Skillsmith by Caffeinity; the footer keeps the caffeinity wordmark and a "made by Caffeinity" line. Skill names,
the `caffeinity-skills` marketplace and the `caffeinity` plugin keep their names, because install
commands depend on them.

### Quality record

Every skill and mod page carries the same block: version, last commit date, which agents it works in,
the nightly check result from `site/health.json`, the last real-world run, and its known limits. All
of it is generated except the real-world run, which is the hand-kept `tested` field on an entry:

```json
"tested": {"date": "2026-10-24", "target": "skills.caffeinity.com",
           "result": "One sentence on what it found.", "evidence": "/#proof"}
```

Add one only with evidence a visitor can open (a site path or an https URL). Without it the page says
"No public run yet".

Two optional lists add rows to the same block. `pairsWith` names a third-party tool
(`name`, `url`, `for`, `needs`: what it costs). `reading` credits an article by someone else that explains
the problem (`title`, `url`, `by`, `for`). Both need https URLs; `skilllib.validate_manifest` checks them.

Want it faster than an hour? Give a skill repo a fine-grained token that can dispatch to
`arm-pz/skills-site` and send `repository_dispatch` with `event_type: skill-updated`. Not required.

### Secrets

None. Every workflow uses its own repo's `GITHUB_TOKEN`. Cloudflare reads the `deploy` branch
through its own GitHub app (installed on `arm-pz/skills-site` only), so nothing about Cloudflare
is stored in GitHub. The manual fallback uses `npx wrangler login` on your own machine. Setup
steps are in README.md, "Connecting Cloudflare Pages".

## How the skills keep each other honest

```
nightly  skills-site  health.yml  (cron 41 3 * * *)
  fetch every published skill at HEAD + tune-skill's scripts at HEAD
  regress.py  =  check_skill.py on every SKILL.md
               + dangling handoffs: "(use X)" where no X exists
               + trigger collisions: two skills quoting the same trigger phrase
  compare with site/health.json
    regression  → one open issue, "Skill health: regressions found", updated nightly
    improvement → site/health.json updated and committed
```

The loop closes through workflow Workflow 10 · maintain-skills (below): the `skill-maintainer` agent, or a person, runs
tune-skill's `regress.py` on the family, fixes each regression in the skill's own repo, re-releases
a skill whose behaviour changed, and runs upstream-check so nothing stays local. When the PR
merges, the next night records the improvement and closes the issue.

```
health.yml (nightly)  ──regression──▶  "Skill health" issue
        ▲                                     │
        │                         weekly scheduled session runs Workflow 10 · maintain-skills
        │                         (or skill-maintainer on demand)
        │                                     ▼
  next night records the      tune-skill fix ─▶ PR in the skill's repo ─▶ merge
  improvement in health.json  ◀──────────── sync.py refreshes the page within the hour
```

A weekly scheduled Claude Code session (Mondays) runs Workflow 10 · maintain-skills over every published skill and opens one
PR per repo it fixes. It never merges, deploys or accepts a baseline on its own. Because the
job pulls tune-skill's scripts at HEAD, an improvement to the checker reaches every skill the next
night. Skills that live elsewhere but are handed off to are listed in `EXTERNAL` in
`tools/agent-skills/health.py`.

To accept an intended change (a new WARN you decided to keep):
`python tools/agent-skills/health.py --accept-all` and `python tools/agent-skills/gen_page.py --write`, then commit `site/health.json` and the pages.

## The workflows (across skills)

Twelve workflows. Each has a number, a plain name and a goal ("Workflow 3 · launch-safely: Decide
whether a site is safe to launch"); older notes call them W1 to W12, and `route_check.py` still
accepts those ids. Defined once in `site/skills.json` (`workflows`) and in
`caffeinity-skills/plugins/workflow-router/skills/workflow-router/references/workflows.md`
(the router's copy, with each step's input and output). They must name the same skills in the same
order; check with `route_check.py`.

| # | Goal | Route |
| --- | --- | --- |
| Workflow 1 · build-a-skill | Build a skill and make it installable | draft-skill or prompts-to-skill → tune-skill → prompts-to-skill-release → skill-to-mod (optional) |
| Workflow 2 · get-found | Get a repo, skill or plugin found | findable → publish-pipeline → upstream-check → get-indexed (optional) |
| Workflow 3 · launch-safely | Decide whether a site is safe to launch | web-preflight → pre-ship-security-red-team → pre-ship-performance-audit → release-gate-chair / -ledger / -validator |
| Workflow 4 · grow-search-traffic | Grow organic search traffic | seo-crawl → keyword-guard → wordsmith → pre-ship-performance-audit (optional) → platform-content (optional) → get-indexed (optional) |
| Workflow 5 · land-a-job | Land a job | recruiter-lens → applicant-kit → application-pilot → career-track (optional) |
| Workflow 6 · decision-memo | Make a decision | research-brief → data-readout (optional) → crash-test or do-better → strategy-memo |
| Workflow 7 · learn-any-topic | Learn any topic | topic-primer → study-system → course-builder (optional, for a class) |
| Workflow 8 · run-cold-outbound | Run cold outbound | cold-email-list-gate → cold-email-ops → sales-copy |
| Workflow 9 · launch-a-product | Launch a one-person product | solo-income-blueprint → site-prompt → production-code → paper-trail → release-gate-chair → platform-content |
| Workflow 10 · maintain-skills | Maintain the skill family | tune-skill (regress.py) → prompts-to-skill-release (optional) → upstream-check; tune-and-ship for one published skill at a time |
| Workflow 11 · audit-agent-skills | Stand up or audit a set of agent skills | skill-estate: the whole sweep this project was, in eight gated phases (inventory, listings, tune, gaps, publish and bundle, trigger tests, discovery, maintenance loop) |
| Workflow 12 · set-up-a-coding-agent | Set up a coding agent for a repo | portable-harness or harness-audit → setup-claude-advisor (optional) → diagnose-usage (optional) → choose-effort (optional) |

Each workflow has an agent in the `caffeinity` plugin: skill-builder, discovery-lead,
release-gatekeeper, seo-lead, job-search-coach, decision-analyst, learning-coach, outbound-lead,
solo-launcher, skill-maintainer, estate-lead and harness-lead (Workflow 1 · build-a-skill to Workflow 12 · set-up-a-coding-agent). Codex has no subagents; there the
`workflow-router` skill names the workflow and the next skill.

### Changing a workflow

1. Edit `references/workflows.md` in workflow-router and `workflows` in `site/skills.json`
   together; never renumber (other skills cite Workflow 3 · launch-safely and Workflow 4 · grow-search-traffic). Each
   workflow in the manifest also needs a `slug` (its page, `/workflows/<slug>/`, named by the
   outcome: `land-a-job`) and a one-sentence `summary`; changing a slug changes a public URL.
2. Run `python -I plugins/workflow-router/tests/test_route_check.py` and
   `python scripts/build_plugin.py --agents-only` in caffeinity-skills; add the agent to
   `plugins/caffeinity/agents.json` for a new workflow.
3. A skill that lives in caffeinity-skills needs an `install` of
   `npx skills add arm-pz/caffeinity-skills --skill <name>` in the manifest and an entry in
   `IN_MARKETPLACE` in `route_check.py`, whether or not a workflow names it yet; the routing
   self-check fails when the set and `plugins/*/skills/` disagree.

## Adding or changing a skill

1. **New skill:** Workflow 1 · build-a-skill. draft-skill (or prompts-to-skill), then tune-skill, then
   prompts-to-skill-release. Make the repo public, fill in its About. The site picks it up within
   the hour; check the run summary for its guessed group, and move it in `site/skills.json` if needed.
2. **Rename a repo** (findable's name decision): rename on GitHub. The redirect does the rest.
3. **Retire a skill:** delete or privatize the repo, or add it to `site/deny.json` with a reason.
4. **Hand-written page:** set `page: bespoke` and write `<name>/index.html`, with the two quality marker
   pairs (one before `</head>`, one where the block should sit); `gen_page.py --check` fails without them.
   Generators touch nothing else on it.
5. **Before a push you are unsure of:** `python <tune-skill>/scripts/regress.py <folder-with-your-skills> --baseline health.json`.

## Running it locally

```
python -m unittest discover -s tools/agent-skills/tests     # pipeline tests
python tools/agent-skills/sync.py                           # what sync would change (needs gh auth)
python tools/agent-skills/build.py                          # needs gh auth
python tools/agent-skills/gen_sitemap.py --write
bash tools/agent-skills/make_dist.sh
python tools/agent-skills/check_dist.py && node tools/agent-skills/verify.mjs local
python -m http.server 8080 --directory dist
```

## Domains

`skillsmith.tech` is the canonical address (`skilllib.SITE`); every canonical tag, the sitemap,
`llms.txt`, the discovery index and the deploy check use it. The `skills-site` Pages project also
serves `www.skillsmith.tech` and `skills.caffeinity.com`, and two Cloudflare Redirect Rules send both
to `https://skillsmith.tech` with the path kept (301). Keep both hostnames attached to the Pages
project: the redirects only fire on hostnames Cloudflare serves.

Nothing in the build can see what Cloudflare does after deploy, so the nightly `edge` job in
`health.yml` runs `tools/agent-skills/check_edge.mjs` against the live site: no page may carry
links rewritten by Email Address Obfuscation (`href="/cdn-cgi/l/email-protection…"` or
`data-cfemail`; `make_dist.sh` wraps address-like page text in `<!--email_off-->`, but a `mailto:` link
needs the wrapper by hand), both hostnames above must answer **301**
(not 302) to the same path, and `/llms.txt` must state the same "N skills and M mods" as the
homepage. It keeps one "Edge drift" issue open until clean. It was first written on 2026-11-04,
when the rule served 302 and `/work/` served obfuscated links while every build gate passed; on
2026-11-20 `/work/`, `/check/`, `/checks/` and `/prose/` were still being rewritten.

## Known gaps

Closed on 2026-10-24:

- skills.caffeinity.com deploys itself: the `skills-site` Pages project serves the `deploy`
  branch, so every merge is live within the hour. Issue #8 closed on the first verified run.

- Workflow 9 · launch-a-product sent policy pages to `paper-trail`, which did not exist. It does now (caffeinity-skills).
- study-system sent class curricula to an unpublished skill. `course-builder` owns them now.
- The three release-gate skills required `caffeinity-stack`, which is not public. They read it
  only when it is installed.
- Nothing ran the health loop's fixes. Workflow 10 · maintain-skills, the skill-maintainer agent and the weekly session do.
- Workflow 4 · grow-search-traffic ended at the rewrite; `platform-content` now carries the owner pages out (optional).

Still open:

- **Search.** Google autocorrects "skills caffeinity" to "caffeine" and its AI Overview still
  describes the 2026-10-20 build. The hub now carries WebSite and Organization JSON-LD; add
  caffeinity.com to Google Search Console, submit `/sitemap.xml` and request indexing of the hub.
- **Directory listings.** DIRECTORIES.md lists every directory, how it takes skills in, the
  text to submit and the status. Submitting is yours (each form needs your account); run
  `python tools/agent-skills/repo_metadata.py --apply` once to add topics and homepages.
- **Trigger tests** run with `bash scripts/run_evals.sh` in caffeinity-skills (about $5, on your login,
  never in CI). Baseline 2026-10-24: 43/52; nine skills under-trigger on direct requests; those are
  Workflow 10 · maintain-skills's next tuning targets.
- **Descriptions past 850 of the 1,024-character limit** (workflow-router 862, study-system 875) leave little
  room for a new boundary; the next edit should cut before it adds.
- Bespoke pages carry hand-written stats (for example tune-skill's file count) that the sync does
  not refresh. Regenerate or edit them when a skill grows.
- If skills still live only on a PC, run `upstream-check` on that folder: it finds unpushed work,
  and anything pushed here gets picked up by the sync.
