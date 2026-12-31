# Changelog

## 0.1.0 (2026-12-31)

First version.

- `SKILL.md`: one-question-at-a-time coaching from weekly notes to a Done / Next / Blocked or need help update, facts kept exactly as written, gaps flagged with [not in your notes — check], and a 5-line prompt to reuse next week.
- `scripts/check_update.py`: stdlib checker that lists numbers and dates in the draft that are not in the notes, likely changes, flagged numbers, and numbers left out of the draft.
- `references/templates.md`: questions, reader guide, draft shape, flag and the 5-line prompt.
- `examples/`: weekly notes, a good draft, a draft with changed numbers, and the worked example.
- `tests/`: 17 script tests. `evals/`: 14 trigger cases routed by hand.
