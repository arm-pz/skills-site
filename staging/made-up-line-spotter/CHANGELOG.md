# Changelog

## 0.1.0 (2026-12-31)

First version.

- `SKILL.md`: checks an AI answer against the user's pasted notes, marks each claim "in the notes", "not in the notes" or "contradicts the notes", lists what to check by hand, and gives a tally. Uses only the user's material.
- `references/marking-guide.md`: the three marks, tricky cases, hand-check order and the helper input format.
- `scripts/spot_lines.py`: stdlib helper that splits an answer into rough claims and suggests candidate note lines by word overlap. Hints only, never marks.
- `examples/`: a weekly update checked against notes, before and after.
- `tests/`: 23 script tests. `evals/`: 14 trigger cases routed by hand.
