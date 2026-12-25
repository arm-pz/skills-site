# Changelog

## 0.1.0 (2026-12-25)

First version, drafted in #skill-requests.

- `scripts/retry_check.py`: 11 fault scenarios against a local mock provider, with PASS, FAIL, UNKNOWN and SKIP.
- `examples/weekly-update/`: the same job before (2 of 11 pass) and after (11 of 11).
- `tests/`: the safe job broken on purpose, each break caught by the matching scenario.
