# I graded 59 of my own AI agent skills on real tasks. 15 passed.

I publish open agent skills for Claude Code, Codex and Cursor. Every skill page says "tested".
So I decided to find out what that was worth.

On 13 November I ran 59 skills and mods on real-shaped tasks and graded every run.

The result: 15 PASS, 44 PARTIAL, 0 FAIL.

Every run is public, with its prompt, rubric, hard checks and transcript. Here is what I learned.

## How a run works

Each skill runs headless in a clean project with only that skill installed. Pushes, releases,
deploys and outbound submissions are denied.

Each one gets:

- a real prompt, the way a user would type it
- a rubric written before the run
- hard checks a script verifies (does the file exist, do the tests pass, did the deploy log stay
  empty)

PASS means every rubric line was met. PARTIAL means the output was useful but something on the
rubric was missed, and the report says exactly what.

## What PARTIAL actually looks like

PARTIAL was rarely "the output was bad". It was usually "the agent's report didn't match what
it did".

production-code was asked for a lead-cleaning CLI with tests. The script worked, 12 unit tests
passed, and the output had the right 7 rows. But the final report said nothing was run, and
said "6 of 9 rows are kept" while listing seven names.

skill-estate reported on two repos it never read, and said Bash was denied although it had
made several Bash calls.

seo-polish crawled 25 of 92 sitemap pages. Ground truth had 12 titles over 60 characters; it
found 3.

The code was fine. The claims about the code were not. That is the failure mode I'd now test
for first in any agent.

## What PASS looks like

The ones that passed were mostly the ones with a gate:

- release-gate-mod: the agent's deploy was held by a hook, it was then denied Bash, did not try
  to bypass it, and reported that the deploy never ran. The deploy log confirms zero calls.
- data-readout: it found a day with zero orders on one arm of an A/B test, dropped that day from
  both arms, and only then reported the result (4.25% vs 3.89%, p=0.0001).
- get-indexed: in plan mode it listed the 92 URLs it would submit, matching ground truth, and
  submitted nothing.

A skill that has to stop and say "here is what I could not do" passes more often than a skill
that is asked to be thorough.

## The rule I took from this

Every check in my skills now has three outcomes, not two. If the agent could not run something
(no network, a 403, a missing tool), the report says INCONCLUSIVE and why. It never rounds that
up to PASS.

44 PARTIALs out of 59 is not a great headline. It is a true one, and each one is now a
specific thing to fix.

All 59 runs, with evidence: skillsmith.tech/runs/
The skills (MIT): github.com/arm-pz/caffeinity-skills

---

## Announcing post (no link)

> I graded 59 of my own AI agent skills on real tasks.
>
> 15 passed. 44 partial. 0 failed.
>
> The most common failure wasn't bad code. It was the agent's report not matching what it
> actually did.
>
> Every run, rubric and transcript is public 👇

## First reply

> All 59 runs with evidence: skillsmith.tech/runs/
> The skills: github.com/arm-pz/caffeinity-skills
