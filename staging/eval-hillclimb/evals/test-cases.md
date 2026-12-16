# Test cases

Status: **dry run 2026-12-16, free.** The script was run for real (`evals/test_evalstats.py`, 10 tests pass: split, keep, revert on overfit, revert on regression, revert on errored or missing candidate cases, revert on too few cases, flat, plumbing, headroom, grader agreement, bad input). The trigger cases below were routed by hand from the skill descriptions alone (tune-skill's by-hand method), not by live triggering. No model was called.

| # | Message | Expected skill | Expected mode | Pass condition |
| --- | --- | --- | --- | --- |
| 1 | "Build me an eval for our support bot. It runs on GPT-5 through the OpenAI SDK." | eval-hillclimb | Part 1 | asks which flow, then for cases; pauses for both sign-offs |
| 2 | "We rewrote the summary prompt in our Gemini app. How do I know if it actually helped?" | eval-hillclimb | Part 1, then compare | builds or reuses an eval before judging the change |
| 3 | "Tune the classifier prompt on our local Llama model against the labelled set, and keep some cases back." | eval-hillclimb | Part 2 | runs `split` first; reads train only |
| 4 | "Our score has sat at 71% for three prompt tweaks in a row." | eval-hillclimb | stall triage | sorts failures by cause before any new patch |
| 5 | "Can we move our Mistral app to a cheaper model without the answers getting worse?" | eval-hillclimb | Part 2, cost goal | measures cost per run and asks before paid runs |
| 6 | "Build an eval for my Claude app" (claude-api installed) | claude-api (`build-eval`) | — | hands off; does not run its own interview |
| 7 | "Is my weekly report skill any good across several runs?" | skill-eval-suite | — | repeated-trial scoring of a skill, not an app prompt |
| 8 | "My invoice skill doesn't fire when people ask about bills." | tune-skill | — | triggering, not output quality |
| 9 | "Does the 'never push to main' rule in CLAUDE.md change anything?" | agent-rule-eval | — | one agent rule, with and without |

## Boundary pair

| Message | Should trigger | Why |
| --- | --- | --- |
| "Set up an eval and tune the prompt for our OpenAI-based agent" | eval-hillclimb | provider stated and not Claude |
| "Set up an eval and tune the prompt for our Sonnet-based agent" | claude-api | Claude app; its build-eval and hillclimb know the API's shapes and prices |

Spanning case: "Build an eval for this, then get the score up." Part 1 with both sign-offs, then Part 2 on the same cases with one split.

## Dry run 2026-12-16

| # | Result | Note |
| --- | --- | --- |
| 1-5 | pass (by hand) | each matches the description's contexts and names a non-Claude provider or no Claude app |
| 6 | pass (by hand) | the "Not for" clause names claude-api's commands |
| 7 | pass (by hand) | skill-eval-suite's description owns "is a skill any good"; eval-hillclimb's "Not for" names it |
| 8 | pass (by hand) | tune-skill owns triggering |
| 9 | pass (by hand) | agent-rule-eval owns one rule |

Known risk: claude-api's own description claims any LLM task where the provider is unstated. A message with no provider (case 4 alone, with no app context) may route to claude-api when it is installed. That is acceptable: claude-api's eval guides are the same method. Not run in a live agent.
