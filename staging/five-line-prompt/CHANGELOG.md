# Changelog

## 0.1.0 (2026-12-31)

First version.

- `SKILL.md`: maps a beginner's rough request onto the five lines from learn.caffeinity.com Lesson 2 (Job, Material, Reader, Shape with a number, Don'ts), asks only for missing lines one at a time, never invents facts, leaves `[fill in]` for skipped lines, and returns one ready-to-paste prompt. Includes the boundary with voice-to-brief and the other beginner skills.
- `references/five-lines.md`: the five lines with plain examples and the question for each missing line.
- `examples/sale-email-before-after.md`: "write something about our sale" before and after.
- `scripts/check_five_lines.py`: stdlib checker for the five labels and a number in Shape.
- `tests/`: 14 script tests. `evals/`: 14 trigger cases routed by hand.
