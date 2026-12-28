# Changelog

## 0.1.0 (2026-12-28)

First version.

- `SKILL.md`: load lessons, write checks first, build, review by someone else, gate, save the lesson.
- `scripts/feedback_gate.py`: `load`, `hash` and `gate`. Reruns lesson and task commands, needs a control to fail on the old mistake, refuses changed files, self-review and results for another version, and stops after the round limit.
- `examples/first-try/`: a real kind of bug in a small form, with the broken and fixed versions.
- `evals/`: 25 script tests and trigger cases routed by hand.
