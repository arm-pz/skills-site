# Changelog

## 0.1.0 (2026-12-31)

First version.

- `SKILL.md`: checks text before it is pasted into a chat app, sorts finds into the Lesson 1 baskets (Accept / Check / Keep out), returns a cleaned copy with numbered placeholders and a one-line verdict.
- `scripts/scan_paste.py`: stdlib scanner for personal details, card numbers (with Luhn check), bank details, passwords, common key formats, login links with tokens, customer or patient records, hidden instructions and invisible characters. Masks every find in the report.
- `references/three-baskets.md`: the baskets in plain words, what the scanner looks for, placeholders and limits.
- `examples/`: a customer email before and after, with the full report.
- `tests/`: scanner tests. `evals/`: 14 trigger cases routed by hand.
