# Skillsmith engine (not deployed)

A small Cloudflare Worker plus one page. A visitor signs in with an access key, pastes a post, and the
Worker starts the "Skill pilot (paste a link)" Action in arm-pz/caffeinity-skills
(caffeinity-skills PR 49). The page follows the run stage by stage (Paste, Read the post, Shape the skill,
Test it, Pack it, Ready) and, when it finishes, shows the test report and offers the skill zip.

The GitHub token lives only in the Worker as a secret. The browser holds the access key for one tab and
nothing else. Cloudflare's free Workers plan covers this; nothing here needs a paid service.

## Files

| File | What it does |
| --- | --- |
| `worker.js` | Serves the page, checks the access key, starts runs, reports progress, returns the report and zip |
| `page.html` | The page: a post going into Skillsmith and a skill coming out, the six stages, sign-in and the result |
| `wrangler.toml` | Worker name and the four plain settings below |
| `test/worker.test.mjs` | 8 tests with GitHub mocked: sign-in, cap, dispatch inputs, stage mapping, zip reading |

Test: `node --test engine/test/worker.test.mjs` (Node 22).

## Before it can run: the secrets, and where each one goes

Nothing below has been added. Each step is the owner's to do.

1. **ANTHROPIC_API_KEY** in GitHub: arm-pz/caffeinity-skills, Settings, Secrets and variables, Actions,
   New repository secret. The Action uses it to run Claude. Without it the run stops at the gate and makes nothing.
2. **GITHUB_TOKEN** in the Worker: a fine-grained personal access token, resource owner arm-pz, repository
   access "Only select repositories" with caffeinity-skills alone, and these permissions only:
   Actions: Read and write (start runs, read their progress and files). Metadata: Read (added by GitHub).
   Give it an expiry. Add it with `npx wrangler secret put GITHUB_TOKEN` from this folder.
3. **ENGINE_ACCESS_KEY** in the Worker: a long random string you hand to judges or invited testers,
   for example the output of `openssl rand -base64 24`. Add it with `npx wrangler secret put ENGINE_ACCESS_KEY`.
   Change it to lock everyone out.

The plain settings are in `wrangler.toml`: `REPO`, `WORKFLOW` (`skill-pilot.yml`), `REF` (`main`) and
`DAILY_CAP` (20 runs a day across everyone, counted from GitHub's own run list).

## To switch it on

1. Merge caffeinity-skills PR 49, so the Action is on `main` (GitHub only starts workflows from there).
2. Add the three secrets above.
3. From this folder: `npx wrangler deploy`. Cloudflare prints a `*.workers.dev` address; a custom domain is optional.
4. Do one run yourself before sharing the key, and read the cost line in its report.

## What it does not do yet

- One shared access key, no per-person accounts.
- Progress inside the longest step ("Shape the skill") is a single stage; the Action doesn't report finer steps.
- Run artifacts are kept for 14 days, after which the download is gone.
