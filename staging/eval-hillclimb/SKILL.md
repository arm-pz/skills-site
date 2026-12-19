---
name: eval-hillclimb
description: Builds an eval for one LLM feature on any model provider (OpenAI, Gemini, a local model, or Claude without the claude-api skill) and then improves a prompt, instruction file, tool description, model choice or effort setting against it, one patch per round, with a held-out test set and a keep or revert rule that catches overfitting. A stdlib script does the numbers (split, noise floor, grader agreement, keep or revert). Use when someone asks for an eval, a test set or a grader for their app, wants to know if a prompt change helped, wants to tune a prompt or cut cost without losing quality, or says their score stopped improving, even if they never say hill-climb. Not for Claude-powered apps where the claude-api skill is installed (use /claude-api build-eval and /claude-api hillclimb), scoring an agent skill or scheduled loop over repeated trials (use skill-eval-suite), whether a skill description triggers (use tune-skill), or one rule in a CLAUDE.md or AGENTS.md (use agent-rule-eval).
---

# eval-hillclimb

Two jobs in order: build an eval a person trusts, then move a score on it without fooling yourself. The method follows Anthropic's "Automating eval design and hillclimbing" post (Lance Martin, 28 Sep 2026), written for any provider. On a Claude app with the claude-api skill installed, hand off to `/claude-api build-eval` and `/claude-api hillclimb` instead, because those know the Claude API's own shapes and prices.

## Ground rules

- **Every run that calls a model costs the user money.** Measure one pass first, show the per-run cost and the planned number of runs, and wait for a yes before any paid loop. An autopilot or dry run never makes a paid call.
- **Two sign-offs are pauses, not formalities:** the input cases and the grader. Show them, wait for a clear yes, and restate the final version if it took several rounds to agree.
- **The judge is never the model under test.** A model grading itself rewards its own habits.
- **Fit the eval into the codebase.** Reuse an existing runner, grader or case sheet and wrap it. Do not impose a framework.
- **Report what ran.** Say which numbers came from real runs and which checks were only written.

## Part 1: build the eval

Open `references/eval-design.md` before you pick a single case. It holds the four properties a usable eval needs, the order to source cases in, how to choose a grader, and how to write a rubric.

1. **Pin one flow.** Find the entry point that takes an input and returns the output that matters, and note the provider, model, prompt, tools and anything else each request carries (files, profile, history). One flow per eval.
2. **Source 15 to 100 cases**, best source first: production transcripts (after asking about retention and personal data), bug reports and tickets, 5 to 10 cases the user writes, then variations you synthesize from those. For every hard case, be able to say why it is hard.
3. **Sign-off 1: the inputs.** Put every case in a markdown table the user can read. Ask what is missing and what does not matter.
4. **Pick the cheapest grader that fits.** Code checks when the output is constrained (exact match, a label, a JSON schema, passing tests). Otherwise an LLM judge with a rubric of checkable claims, not a 1 to 5 scale. For a comparison with a baseline, show the judge both outputs in random order without saying which is which.
5. **Sign-off 2: the grader.** Grade a handful of cases, show the scores and reasons, and ask whether the user would have scored any differently. Read a sample of scored outputs yourself before trusting the grader.
6. **Write the runner** so it emits one JSON line per case per repetition in the shape `scripts/evalstats.py` reads (`case`, `rep`, `score` 0 to 1, optional `error` and `stop_reason`) and keeps one full transcript per case.
7. **Baseline and the three checks.** Run the grader twice on the same outputs and compare with `evalstats.py agree`. Run `evalstats.py summary` for plumbing (errors and cut-off answers) and headroom. Fix the eval before you climb on it.

## Part 2: climb

Open `references/hillclimb-loop.md` before round one. It has the surface choices, the overfitting list, the stall triage and the report format.

1. **Set one goal:** a higher score, or a lower cost with the score held. On a saturated eval, choose cost.
2. **Agree the surfaces** the loop may edit (system prompt, instruction or skill files, tool descriptions, model, effort and other parameters, harness code) and what is off limits. Text surfaces are cheapest and easiest to attribute.
3. **Split once:** `python scripts/evalstats.py split cases.jsonl --test-frac 0.3 --seed 7 > split.json`. The loop reads train transcripts only. The test set is scored every round and never read.
4. **Check the noise floor** with `summary --split split.json`. If it is wider than the smallest gain worth acting on, add cases or repetitions before round one.
5. **Each round:** read the previous train failures, find the cause, and make one patch that fixes the cause (rewrite the section that produces it, add the missing rule). Run, then `python scripts/evalstats.py compare kept.jsonl cand.jsonl --split split.json`, where `kept.jsonl` is the last version you kept (the baseline before round one). Exit 0 keep, 10 revert, 20 flat. A candidate with more errored, cut-off or missing cases than the kept version reverts, whatever its score. Follow the call: a regression anywhere reverts, train up with test flat reverts as suspected overfitting.
6. **After two or three flat rounds,** stop patching and sort each remaining train failure by cause: real model failure, ambiguous case, wrong grader, harness error, or noise. Fix the eval where it is wrong and climb only on real failures.
7. **Finish** on the best version by test score for the goal, and report against baseline with intervals. If the gain is inside the noise, say so and advise against merging it.

## Hand off

- A Claude app with the claude-api skill available goes to `/claude-api build-eval` and `/claude-api hillclimb`.
- Repeated-trial scoring of an agent skill or scheduled loop goes to `skill-eval-suite`.
- Whether a skill's description triggers goes to `tune-skill`. One agent rule goes to `agent-rule-eval`.

## Report

Lead with the decision: merge the best version, or keep the baseline. Then baseline and final scores on train and test with intervals, the cost per run before and after when cost was the goal, the patches kept and reverted with one line each, any eval fixes made during stall triage, and what was not run.
