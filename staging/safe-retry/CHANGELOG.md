# Changelog

## 0.1.0 (2026-12-25)

First version, drafted in #skill-requests.

- `scripts/retry_check.py`: 12 fault scenarios against a local mock provider, with PASS, FAIL, UNKNOWN and SKIP.
- `examples/weekly-update/`: the same job before (2 of 12 pass) and after (12 of 12).
- `tests/`: the safe job broken on purpose, each break caught by the matching scenario.
