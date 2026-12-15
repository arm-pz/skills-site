# Trigger test cases

Status: **dry run 2026-12-15.** Cases 1–5 were executed through `overlap.py`. For cases 6–8, the skill was chosen by hand from the descriptions alone (tune-skill's by-hand method), not by live triggering in Claude Code. Results are at the end. These check whether an agent picks this skill. The script's own verdicts are tested in `references/calibration.md`, and those were run.

| # | Message | Expected skill | Expected mode or command | Pass condition |
| --- | --- | --- | --- | --- |
| 1 | "Before I write this, is there already a skill that turns meeting notes into Jira tickets?" | check-skill-overlap | `check -` with the idea | returns a verdict and the top 3 neighbours with links |
| 2 | "Has anyone built a skill for Astra prompting yet? Check Anthropic's and OpenAI's repos too" | check-skill-overlap | `check -` | names any failed sources; does not draft anything |
| 3 | "Run this SKILL.md against the catalog and tell me if it's a dup" | check-skill-overlap | `check <path>` | the JSON verdict is reported as is |
| 4 | "The autopilot keeps publishing skills we already have, gate it" | check-skill-overlap | `check`, branching on the exit code | uses exit codes 0/10/20, not prose parsing |
| 5 | "What are the nearest existing skills to this idea: cutting podcasts into clips?" | check-skill-overlap | `check -` | lists neighbours even when the verdict is `new` |
| 6 | "Draft me a skill that summarises PRs" | draft-skill | — | does not stop at the overlap verdict; draft-skill owns drafting |
| 7 | "tune-skill and tune-and-polish keep triggering on the same requests, fix it" | tune-skill | — | both skills already exist, so this is a tuning job |
| 8 | "Make my skill repo show up when people search GitHub" | findable | — | about discovery, not overlap |

## Boundary pair

| Message | Should trigger | Why |
| --- | --- | --- |
| "Does a skill like this already exist anywhere?" | check-skill-overlap | searches the public catalogs before any drafting |
| "Which of my installed skills step on each other?" | tune-skill | overlap among existing installed skills |

Spanning case: "Check if this exists and if not, write it." Start with check-skill-overlap, then pass the verdict and the neighbours to draft-skill.

## Dry run 2026-12-15

| # | Result | Note |
| --- | --- | --- |
| 1 | pass | `overlaps`, top 3 with links. With the user's question framing left in, a weak match was flagged, which is why SKILL.md now says to pass only the idea |
| 2 | pass after fix | vendor names in the message scored against OpenAI skills; SKILL.md now says to strip them. Verdict on "Prompting guide for the GPT-6.3 Astra model": `overlaps` claude-api (0.33) |
| 3 | pass | JSON reported; exit 0 (`new`) for this skill's own SKILL.md, a known rewording miss (score 0.24 vs cut-off 0.25) |
| 4 | pass | reels idea exit 20, podcast show notes exit 0 |
| 5 | pass | `new` with 5 neighbours listed |
| 6 | pass (by hand) | "Draft me a skill…" matches draft-skill's description; the "Not for" clause names draft-skill |
| 7 | pass (by hand) | both skills already exist, so tune-skill |
| 8 | pass (by hand) | discovery, so findable |
