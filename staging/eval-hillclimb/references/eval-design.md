# Eval design

Open this before choosing cases, and again before the baseline run. Each section is a check the eval has to pass before anyone climbs on it.

## Four properties of a usable eval

| Property | What it means | How it fails |
| --- | --- | --- |
| Cases mirror production | The cases are what the user cares about, not what was easy to generate or grade | A high score that does not move with real complaints |
| Stronger setups score higher | A stronger model or more thinking effort should score better | Flat scores across models usually mean ambiguous cases or a miscalibrated grader |
| Headroom at the top | The best model at its highest effort still scores well below 100% | Above about 95% there is nothing left to climb; climb cost instead |
| Low run-to-run variance | The same setup gives about the same score twice | Ambiguous tasks, a grader that changes its mind, mixed effort settings, or state left over from an earlier trial (a file, a git history) that hands over the answer |

A case that fails on every run, however many repetitions, is usually a broken case, not a hard one. A good case is one where two people who know the domain would give the same verdict, and where everything the grader checks is stated in the task.

## Choosing hard cases

- Pick cases because a person judged them hard, and write down why each one is hard before including it.
- Do not pick only the cases today's model fails. That samples the weak spots of one model and makes the eval about that model.
- Include specific production failures from traffic, bug reports and tickets.
- Do not trust user traffic alone. People try what they expect to work, so traffic skews easy.

## Where cases come from, best first

1. Production transcripts or logs. Before pulling any, ask about retention rules and personal data. If the data cannot sit in the repo, store only identifiers and fetch at run time, or rewrite each case so it keeps the shape and difficulty without the identifying details (show the rewrites).
2. Bug reports, support tickets, "this went wrong" threads.
3. Five to ten cases the user writes. Treat them as a seed: they lean toward what is memorable, not what is frequent.
4. Variations you synthesize from the codebase, anchored on the user's real cases and one sentence from them on what makes a case hard. Never synthesize cold.

Fifteen cases is the floor; below that one flaky case swings the score. If the user plans to climb, size the set for the change they want to detect: the noise floor of a pass rate is roughly 1/sqrt(cases x repetitions), so 25 cases x 2 repetitions is about plus or minus 14 points. Show that number next to the gain they would act on.

## Grader choice, cheapest first

- **Code** when the output is constrained: exact match, a label from a fixed set, JSON that matches a schema, tests that pass.
- **LLM judge** when the output is open. The judge reads the input, the output and a rubric, and returns a score with its reasoning. Use a different model from the one under test.
- **Pairwise judge** when comparing against a baseline: both outputs, random order, no label saying which is the baseline.

## Writing the rubric

Write the rubric as claims a reader can check true or false ("names the refund limit", "does not promise a delivery date"), not a 1 to 5 scale. Every claim must be something the task itself asks for. A grader that demands a step the task never mentioned is a grader bug, and it shows up later as a case that scores flat no matter what you change.

## Baseline checks

Run these on the first full pass, before any round:

- **Grader agreement:** grade the same outputs twice and run `evalstats.py agree first.jsonl second.jsonl`. A change rate above 5% means the rubric is too loose.
- **Plumbing:** `evalstats.py summary` counts rows with an `error` and rows cut off at the output limit. Those are infrastructure, not model behaviour. Fix them first.
- **Headroom:** `summary` warns at 95% or more. Suggest climbing cost or latency instead of quality.
- **Read transcripts:** open a sample of scored transcripts, including a few passes. A grader is not trusted until someone has read its verdicts.
