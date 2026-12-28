# stop-repeat-feedback

An agent skill for when you keep giving your AI agent the same feedback.

You correct it, it agrees, and the mistake comes back next week. This skill turns each correction into a lesson the next task has to pass. A script then answers READY, HOLD or STOP.

## Example

A quiz praised people for getting an answer "right the first time" after two wrong tries. It was fixed and saved as a lesson with two commands:

- the check runs against the current quiz and has to pass
- the control runs the same check against the old, broken quiz and has to fail

If a later edit brings the bug back, the gate says:

```
"verdict": "HOLD",
"problems": ["lesson first-try: failed with exit 1: ..."]
```

Try it from this folder:

    python scripts/feedback_gate.py gate examples/first-try/task.json --lessons examples/first-try/lessons.jsonl --run

## How it works

1. Load the lessons that apply to this task.
2. Write the outcome and the checks before building.
3. Build, and run every check on the real result.
4. A different agent, a fresh session or a person checks the exact same files. Changing a file, a check, a gap or a lesson cancels that review.
5. The gate reruns the commands and decides. It allows three rounds by default, then says what a person needs to settle.
6. Save any new failure as a lesson.

It works for writing, designs and pages as well as code. Where no command can judge the work, the builder and the reviewer each write down what they saw.

## Limits

- It cannot make an agent use it. Put the gate in CI, a hook or a scheduled job for that.
- It cannot wake another agent.
- It reruns commands, but it cannot tell whether written evidence is true or whether two names are two reviewers.
- `--run` executes commands stored in the files. Read them first.

## Similar projects

- [repo-task-proof-loop](https://github.com/DenisSergeevitch/repo-task-proof-loop) and [proof-loop](https://github.com/LeoStehlik/proof-loop) go deeper on separating builder and verifier for coding tasks in a repo.
- [lesson-gate](https://github.com/Furox-Art/lesson-gate) goes deeper on the lesson ledger, with a CLI and packages.

This one joins the two ideas in a small form: one script, two files, and work that isn't only code.

## Install

    git clone https://github.com/skill-smith/stop-repeat-feedback ~/.claude/skills/stop-repeat-feedback

The script needs Python 3.8 or later and nothing else.

## Status

0.1.0. The script's 38 tests pass. The trigger cases in `evals/test-cases.md` were routed by hand, not run live. Nobody has yet measured whether it reduces repeated feedback on real work.

## License

MIT
