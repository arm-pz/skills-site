# Case sheet

Record before running:

| Field | What to capture |
| --- | --- |
| Task | Stable ID and verbatim developer prompt |
| Docs | Baseline and changed snapshot identifiers; one edit; shared entry point |
| Fixture | Immutable inputs, clean copy per run, permitted local tools |
| Runner | Agent/model version, settings, time/tool limits, clean context |
| Checks | Exact expected artifact or behavior, known-good and known-bad examples, prohibited side effects |
| Evidence | Observed retrieval path or unknown, output path and check result, saved trace if available |

Example: ask an agent to export provided rows for use in a spreadsheet using a mock SDK. Both versions start with the same two rows, one containing a comma in a name. Change only where the docs explain the export option; don't quote the option in the prompt. Parse the result and compare the header, field order and exact rows. A line that splits the comma-containing name into two cells must fail. Do not grade on whether the output merely looks like CSV.

Run log:

| Trial | Docs snapshot | Runner | Docs observed | Output/check | Outcome | Failure class | Finding | Next docs change |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| A1 | baseline | pinned | path or unknown | evidence link or absent | PASS / FAIL / NOT RUN | class or n/a | exact reason | one edit or none |
| B1 | changed | same as A1 | path or unknown | evidence link or absent | PASS / FAIL / NOT RUN | class or n/a | exact reason | one edit or none |

Failure class is one of: not found, found but not followed, incorrect execution, insufficient evidence.
