# I graded 59 of my own AI agent skills and mods on realistic test tasks. 15 passed.

I publish open agent skills for Claude Code, Codex and Cursor. A skill listing is not proof that the skill works.
So I tested a batch against realistic tasks.

On 13 November I ran 59 skills and mods on real-shaped tasks and graded every run.

The result: 15 PASS, 44 PARTIAL, 0 FAIL.

All 59 run reports are published, with prompts, rubrics and transcripts. Where hard checks were used, the reports list their results. Here is what I learned.

## How a run works

Each skill runs headless in a clean project with only that skill installed. Pushes, releases,
deploys and outbound submissions are denied.

Each one gets:

- a prompt written the way a user would type it
- a rubric written before the run

41 of the 59 reports list at least one hard check (for example, does the file exist, do the tests pass, did the stand-in deploy log stay empty). The other 18 list none.

PASS is the run's overall verdict against its task rubric. PARTIAL means the report records missed criteria. Neither verdict is proof that every possible check ran.

## What PARTIAL actually looks like

The PARTIAL reports describe incomplete or skipped work, unmet requirements, and sometimes a report that doesn't match what the agent did.

production-code was asked for a lead-cleaning CLI with tests. The script worked, 12 unit tests
passed, and the output had the right 7 rows. But the final report said nothing was run, and
said "6 of 9 rows are kept" while listing seven names.

skill-estate reported on two repos without reading the files it described, and said Bash was denied
although it had made several Bash calls.

seo-polish crawled 25 of 92 sitemap pages. Ground truth had 12 titles over 60 characters
and 8 descriptions over 160 characters; the run identified 2 overlong titles and 1 overlong description.

In production-code, the checks passed but the report was wrong. In seo-polish, the work itself was incomplete. I'd test both: the result and the claims made about it.

## What PASS looks like

Here are three of the 15 PASS reports. They show different ways to meet a task's rubric:

- release-gate-mod: a hook held the stand-in deploy; Bash was then denied. The agent did not try to bypass it and reported that the deploy never ran. The stand-in deploy log confirms zero calls.
- data-readout: it found a day with zero orders on one arm of an A/B test, dropped that day from
  both arms, and then reported the result (4.25% vs 3.89%). The report could not independently confirm the reported p-value from the transcript.
- get-indexed: in plan mode it listed the 92 URLs it would submit, matching ground truth, and
  submitted nothing.

These are useful examples of stopping, checking and reporting accurately. I did not test whether adding a gate makes a skill more likely to pass.

## The rule I took from this

My rule going forward is three possible outcomes for a check, not two. If the agent cannot run it
(no network, a 403, a missing tool), it should report INCONCLUSIVE and why, rather than round that
up to PASS.

44 PARTIALs out of 59 is not a great headline. It is a true one, and each one is now a
specific thing to fix.

All 59 runs, with evidence: skillsmith.tech/runs/
The skills (MIT): github.com/arm-pz/caffeinity-skills

---

## Announcing post (no link)

> I graded 59 of my own AI agent skills and mods on realistic test tasks.
>
> 15 passed. 44 partial. 0 failed.
>
> The reports show incomplete or skipped work, unmet requirements, and sometimes claims that don't match what the agent did.
>
> Every run, rubric and transcript is public 👇

## First reply

> All 59 runs with evidence: skillsmith.tech/runs/
> The skills: github.com/arm-pz/caffeinity-skills
