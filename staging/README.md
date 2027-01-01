# staging

Skills drafted here before they get their own repo. Nothing in this folder is deployed: `make_dist.sh`
copies only the static pages and generated skill pages, and `sync.py` reads skills from `arm-pz/<name>`
and `skill-smith/<name>` repos, not from here.

To publish one, add it to `staging/publish.json` (name, About text, extra topics) and merge to main.
The `publish staged skills` workflow runs tune-skill's validator, creates the public repo `skill-smith/<name>`,
pushes the folder, sets About, homepage and topics, and triggers the site sync. Once the repo exists, it is
the source of truth: make edits there, and delete the folder here and its `publish.json` entry. The workflow needs the
`SKILL_REPO_TOKEN` secret (see the comment at the top of `.github/workflows/publish-staged.yml`).
Folders not listed in `publish.json` stay drafts.

## How #skill-requests feeds this folder

From 2026-12-15 the Slack channel #skill-requests runs end to end with no manual GitHub step:

1. Someone posts a link, article, X post or idea as a new message in #skill-requests.
2. A Claude run picks it up (:eyes:) and runs `check-skill-overlap` against Skillsmith, caffeinity-skills,
   and the Anthropic, OpenAI and Gemini CLI skill catalogs. A `duplicate` stops here, and the thread says
   which skill already covers it.
3. Otherwise it runs Workflow 1 (draft-skill or prompts-to-skill, then tune-skill's validator, then a free
   dry run of the trigger cases) and opens a skills-site PR adding `staging/<name>/` and its `publish.json` entry.
4. The PR goes through the PR Graph gate. On merge, `publish staged skills` creates `skill-smith/<name>`,
   pushes it and sets its About text and topics.
5. The thread gets the result (:white_check_mark:), or :warning: with what needs a person.

| Folder | Ladder level | Status |
| --- | --- | --- |
| `project-memory/` | 1 | 0.1.0, drafted 2026-12-25: sourced project index, conflicting observations and expiring instructions; overlap new (0.216 final), validator 0 FAIL/0 WARN, 12/12 offline replay tests, 10/10 description-only manual routing. No live customer or model evaluation; listed in `publish.json` |
| `skill-eval-suite/` | 3 | 0.4.0, drafted 2026-11-24 (first named eval-harness, renamed to avoid collisions): Uber suite mix, EDD gates, pipeline gate checks, per-skill token windows; 60 script checks pass; not yet run on a real loop |
| `check-skill-overlap/` | 2 | 0.1.0, drafted 2026-12-15 from #skill-requests: checks a proposed skill against Skillsmith, caffeinity-skills, Anthropic, OpenAI and Gemini CLI catalogs (875 skills) and returns new / overlaps / duplicate; dry run 8/8; listed in `publish.json` |
| `eval-hillclimb/` | 3 | 0.1.0, drafted 2026-12-16 from #skill-requests (Anthropic's eval design and hill-climbing post): builds an eval for an LLM feature on any provider and climbs a prompt or setting against it with a train/test split; stdlib `evalstats.py` with 10 passing tests; trigger cases routed by hand; listed in `publish.json` |
| `log-papercut/` | 3 (feeds it) | 0.1.0, drafted 2026-11-24: always-on friction reports; 20 script checks pass with a fake `gh` |
| `job-feed/` | 1 (feeds land-a-job) | 0.1.0, drafted 2026-12-20 from #skill-requests: Firecrawl feed to a deduped, readable shortlist handed to recruiter-lens and applicant-kit; overlap `overlaps` (application-pilot 0.32, boundary written); validator 0 fail; trigger dry run 9/9 by hand; not tested against the live feed; listed in `publish.json` |
| `invariant-graph/` | 3 | Reviewed v1, drafted 2026-12-19: whole-tree architecture invariants and commit attribution; 8 runner tests, 8/8 description-only routing; pinned PR Graph pilot 5 PASS; no workflow deployed; listed in `publish.json` |
| `voice-to-brief/` | 1 | 0.1.0, drafted 2026-12-23 from #skill-requests: rough spoken or typed request to one paste-ready prompt, corrections applied only where they reach, stops before running; overlap `new` (0.14; deeper-not-bigger 0.24 on a second wording); validator 0 fail 1 warn; `brief_check.py` 8 reference briefs pass, 11 broken briefs fail; trigger cases routed by hand 9/9; three-way context test not run; listed in `publish.json` |
| `capture-taste/` | 2 | 0.1.0, drafted 2026-12-25 from #skill-requests (Greg Isenberg 35:00-37:47): rejection-driven scoped `taste.md` (`project:` / `domain:` / `global`), unwritten-pattern synthesis, `voice-to-brief` constraint preservation, no-rewrite honest review gate; overlap `new` (0.13 / 0.17 on final SKILL.md); validator 0 fail 1 warn; `taste_check.py` 13/13 tests pass; trigger cases routed by hand 9/9; listed in `publish.json` |
| `stop-repeat-feedback/` | 3 | 0.1.0, drafted 2026-12-28: repeated corrections become lessons the next task must pass, with a different reviewer on the exact files and a READY/HOLD/STOP script; overlap `new` (0.19; 0.22 on a wider wording); validator 0 fail 0 warn; 38 script tests pass; trigger cases routed by hand 9/9; effect on real work not measured; listed in `publish.json` |
| `safe-retry/` | 3 | 0.1.0, drafted 2026-12-25 from #skill-requests: breaks a recurring job against a local mock (lost confirmation, crash, lookup lag, overlap and more) and checks duplicates, retry limits, spend caps and receipts; overlap `new` (0.18); validator 0 fail 1 warn; 21 tests pass; worked example goes from 2 of 12 to 12 of 12; trigger cases routed by hand 9/9; not run on a real job; listed in `publish.json` |
| `character-locomotion-setup/` | 2 | 0.1.0, drafted 2026-12-28: 7-step biomechanics setup + stdlib clip checker for 3D character locomotion; overlap `new` (0.07); validator 0 fail 0 warn; 30 script tests pass; trigger cases routed by hand 14/14; not tried on a real tool export; listed in `publish.json` |
| `five-line-prompt/` | 1 | 0.1.0, drafted 2026-12-31 for the learn.caffeinity.com blog (Lesson 2): rough beginner request to one paste-ready five-line prompt (Job, Material, Reader, Shape with a number, Don'ts), asks only for missing lines one at a time, `[fill in]` for skipped lines; overlap `new` (0.15), `overlaps` vs batch siblings and voice-to-brief (boundaries written); validator 0 fail 0 warn; 14 script tests pass; trigger cases routed by hand 14/14; listed in `publish.json` |
| `made-up-line-spotter/` | 1 | 0.1.0, drafted 2026-12-31 for the learn.caffeinity.com blog (Lesson 3): marks each claim in an AI answer against the user's pasted notes, with a hand-check list and tally; overlap `new` (0.14); validator 0 fail 0 warn; 23 script tests pass; trigger cases routed by hand 14/14; listed in `publish.json` |
| `paste-safety-check/` | 1 | 0.1.0, drafted 2026-12-31 for the learn.caffeinity.com blog (Lesson 1 baskets): checks text before a beginner pastes it into a chat app, returns a cleaned copy with numbered placeholders and a safe / cleaned / don't paste verdict, secrets masked; overlap `new` (0.17); validator 0 fail 0 warn; 51 script tests pass; trigger cases routed by hand 14/14; listed in `publish.json` |
| `weekly-update-coach/` | 1 | 0.1.0, drafted 2026-12-31 for the learn.caffeinity.com blog: beginner coaching from messy weekly notes to a Done / Next / Blocked update, numbers kept as written, gaps flagged; stdlib `check_update.py` with 17 passing tests; overlap `new` (0.17), `overlaps` within batch (boundaries written); validator 0 fail 0 warn; trigger cases routed by hand 14/14; listed in `publish.json` |
| `rag-plain-english/` | 1 | 0.1.0, drafted 2026-12-31 for the learn.caffeinity.com blog: teaches RAG to non-engineers with closed-book quiz vs open-book binder, a two-try exercise with their own notes, and a 3-question self-check; overlap `new` (0.17); validator 0 fail 0 warn; no script; trigger cases routed by hand 14/14; listed in `publish.json` |

`evals/known-bad/` at the repo root is this site's own known-bad set, with four entries (two real incidents, two synthetic) and a control for each.

`discovery/` holds the findable kit for both skills: About text, topics, release notes, site pages, distribution list and the commands to publish them.
