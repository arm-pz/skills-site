# Trigger test cases

Status: **dry run 2026-12-25, by hand**, from the descriptions alone, against safe-retry and its closest neighbours. Nothing was triggered live in Claude Code.

| # | Message | Expected | Picked by hand | Result |
| --- | --- | --- | --- | --- |
| 1 | "The invoice job timed out. Is it safe to rerun?" | safe-retry | safe-retry | pass |
| 2 | "A client got our weekly update twice, fix the script" | safe-retry | safe-retry | pass |
| 3 | "I'm putting this reminder script on a cron, anything I should worry about?" | safe-retry | safe-retry ("before putting any send on a schedule") | pass |
| 4 | "My agent retried a failing API call all night and ran up a bill" | safe-retry | safe-retry ("an agent keeps retrying", spend caps) | pass, close: diagnose-usage fits if the bill is Claude usage |
| 5 | "Did the 9am email go out or not? The log just says timeout" | safe-retry | safe-retry ("did this already send?") | pass |
| 6 | "My agent calls the model after every step, cut the tokens" | agent-step-graph | agent-step-graph | pass |
| 7 | "Check this email before you send it to Priya" | email-preflight | email-preflight | pass |
| 8 | "Reply rates are dropping, are we mailing this list too often?" | cold-email-ops | cold-email-ops | pass |
| 9 | "CI is failing on this PR, fix it and rerun" | none of these | none (no outside action repeated) | pass |

9 of 9 by hand. Case 4 is the nearest miss.

## Overlap check

`check-skill-overlap`, 892 skills, all 8 sources read: `new` on two wordings (closest agent-step-graph 0.146, email-preflight 0.166). It scores shared words and can miss a duplicate in other words, so these were also read by hand:

- **agent-step-graph** resumes at the failed step. It does not ask whether a lost step took effect outside.
- **email-preflight** checks one email's content before it is sent.
- **cold-email-ops** and **cold-email-list-gate** deal with volume, lists and deliverability.
- **twilio-reliability-patterns** (OpenAI plugins) covers backoff on 429s for one provider and does not test a job.
