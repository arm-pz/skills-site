# The two records

Copy the files in `examples/first-try/` and edit them.

## lessons.jsonl

One JSON object per line.

| Field | Needed | Meaning |
| --- | --- | --- |
| `id` | yes | Short and unique, such as `first-try` |
| `scope` | yes | Where it applies, such as `lessons` or `releases`. `all` loads every time |
| `rule` | yes | One sentence saying what to do |
| `evidence` | yes | What went wrong, when, and where to see it |
| `check` | no | Command that exits 0 when the live file is right |
| `control` | no | The same check pointed at a saved copy of the mistake. It must exit 1 |
| `retired` | no | Who retired it and why. A retired lesson is not loaded |

## task.json

| Field | Meaning |
| --- | --- |
| `task`, `outcome`, `builder` | Text. `outcome` is one sentence |
| `scopes` | Scopes this task touches. The gate lists the lessons it did not load, so a missing scope shows |
| `files` | `path` and `sha256` for each file, from the `hash` command |
| `round`, `max_rounds` | Whole numbers. The defaults are 1 and 3 |
| `checks` | Each has `id`, `claim`, and either `check` (with an optional `control`) or two written results |
| `lesson_results` | Written results for lessons that have no command, keyed by lesson id |
| `review` | `reviewer`, `revision`, `verdict` (`pass` or `fail`) and `disagreements` (an empty list if none) |
| `gaps` | What was not tested: `what`, `needs`, and `blocks`. A gap blocks unless `blocks` is false |

A written result is `{"result": "pass", "evidence": "...", "revision": "..."}`, once under `builder` and once under `reviewer`.

`revision` comes from the `hash` command. It stands for the exact set of files, so a result for an older version is refused.

## Commands

- A list with one argument per item: `["{python}", "check.py", "page.html"]`. No shell, so no pipes or `&&`. Put those in a script.
- `{python}` becomes the Python running the gate.
- Commands run in the folder that holds `task.json`. File paths are read from there too.
- Each has 600 seconds unless `--timeout` says otherwise.
- A control must exit exactly 1. A crash or a missing file gives another code in most tools and is refused. An uncaught Python error also exits 1, so look at the control's output in the report.
