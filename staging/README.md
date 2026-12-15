# staging

Skills drafted here before they get their own repo. Nothing in this folder is deployed: `make_dist.sh`
copies only the static pages and generated skill pages, and `sync.py` reads skills from `arm-pz/<name>`
repos, not from here.

To publish one, add it to `staging/publish.json` (name, About text, extra topics) and merge to main.
The `publish staged skills` workflow runs tune-skill's validator, creates the public repo `skill-smith/<name>`,
pushes the folder, sets About, homepage and topics, and triggers the site sync. Once the repo exists, it is
the source of truth: make edits there, and delete the folder here. The workflow needs the
`SKILL_REPO_TOKEN` secret (see the comment at the top of `.github/workflows/publish-staged.yml`).
Folders not listed in `publish.json` stay drafts.

| Folder | Ladder level | Status |
| --- | --- | --- |
| `skill-eval-suite/` | 3 | 0.4.0, drafted 2026-11-24 (first named eval-harness, renamed to avoid collisions): Uber suite mix, EDD gates, pipeline gate checks, per-skill token windows; 60 script checks pass; not yet run on a real loop |
| `check-skill-overlap/` | 2 | 0.1.0, drafted 2026-12-15 from #skill-requests: checks a proposed skill against Skillsmith, caffeinity-skills, Anthropic, OpenAI and Gemini CLI catalogs (875 skills) and returns new / overlaps / duplicate; dry run 8/8; listed in `publish.json` |
| `log-papercut/` | 3 (feeds it) | 0.1.0, drafted 2026-11-24: always-on friction reports; 20 script checks pass with a fake `gh` |

`evals/known-bad/` at the repo root is this site's own known-bad set, with four entries (two real incidents, two synthetic) and a control for each.

`discovery/` holds the findable kit for both skills: About text, topics, release notes, site pages, distribution list and the commands to publish them.
