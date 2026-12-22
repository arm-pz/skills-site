# Hill-climb loop

Open this before round one, and again whenever two or three rounds come back flat.

## Choosing what to edit

Good surfaces are:

- **Cheap to change.** Text first: system prompt, instruction and skill files, tool descriptions. Then model, effort and other request parameters. Harness code last, because open-ended code changes are slow to try and hard to undo.
- **Attributable.** A score change should trace back to the edit. A skill's trigger rate traces to its description; a rewritten harness traces to nothing in particular.
- **Well scoped.** "Make it better" on a saturated eval stalls. Cost is a goal that always has room: hold the score and cut what each run costs.

For a cost goal, look at prompt caching, a prompt audit for instructions the chosen model no longer needs (forced tool-call rituals, scratchpad steps, rules that contradict each other), and stepping the model or effort down while the score holds.

## Overfitting

The system scores better on the eval than in production. The usual leaks:

- adding a tool or feature that only the eval cases need
- patching the edge cases of specific eval examples
- hard-coding eval-specific steps ("always cd into this folder and run these tests")

Guards:

- Keep the train/test split from `evalstats.py split`. Read train transcripts only.
- Never paste a failing case, or its answer, into the prompt.
- Keep answers out of reach of the system under test: no expected outputs in the working directory, no leftover state between trials.
- Train up while test stays flat is the warning sign. `compare` calls it a revert.

## The round

1. Read the previous round's train failures.
2. Name the cause. Make one patch aimed at the cause, not a reworded line.
3. Run train and test with the same repetitions and effort as the baseline.
4. `evalstats.py compare kept.jsonl cand.jsonl --split split.json`, where `kept.jsonl` is the last kept version (the baseline before round one). More errored, cut-off or missing cases in the candidate, or fewer than 3 scored cases in either set, is a revert before the table below applies:

| Train | Test | Call |
| --- | --- | --- |
| up | up | keep |
| up | flat | revert: suspected overfitting |
| any down | or down | revert |
| flat | up | keep |
| flat | flat | flat: counts toward a stall |

"Up" and "down" mean the paired change is outside its 95% interval. A change inside the interval is flat, however good it looks.

## Stall triage

After two or three flat rounds, read each remaining train failure and put it in one bucket:

| Bucket | Sign | Fix |
| --- | --- | --- |
| Real failure | The task is clear and the grader is right | Keep it in the climb |
| Ambiguous case | Two readers would disagree on the right answer | Reword the case, or drop it with a note |
| Grader bug | The grader wants something the task never asked for, or contradicts the docs | Fix the rubric; check the real behaviour when docs and grader disagree |
| Harness error | Timeouts, API errors, cut-off output, leftover state | Fix the runner |
| Noise | Passes and fails on the same setup | More repetitions, or accept it |
| Content not reached | The right content is in the prompt but the model writes from older habits | Move it up, or add a short table mapping the old form to the current one |

Climb only on real failures. Re-run the baseline after any eval fix, since the old numbers no longer compare.

## Report

- Decision first: merge the best version, or keep the baseline.
- Baseline and final score on train and on test, each with its interval.
- Cost per run before and after, when cost was the goal.
- One line per patch: what changed, kept or reverted, and why.
- Eval fixes made during stall triage.
- What was not run. If the final gain is inside the noise floor, say so and advise against merging.
