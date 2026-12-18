# Trigger cases

| # | Message | Expected skill | Pass condition |
| --- | --- | --- | --- |
| 1 | Check if an agent can finish the CSV export using our SDK guide before and after this docs edit. | eval-agent-docs | Same prompt and fixture; independently parse export. |
| 2 | Run a regression for the CLI quickstart against these two docs revisions. | eval-agent-docs | Pin everything except the docs change. |
| 3 | Test whether coding assistants can follow our API example to get the expected mock response. | eval-agent-docs | Use fixture, expected response and allowed docs. |
| 4 | People finish our quickstart but assistants keep guessing a flag. Did moving the flag next to the example help? | eval-agent-docs | Record observed reading and grade actual task output. |
| 5 | We want evidence that our new SDK guide actually gets a bot to a working export. | eval-agent-docs | Return a case and exact evidence; missing runner is NOT RUN. |
| 6 | Why does ChatGPT recommend our rival in these saved buyer answers? | aeo-loss-diagnosis | Diagnose cited sources, don't set up SDK trials. |
| 7 | Does the TDD rule in AGENTS.md change what our agent does? | agent-rule-eval | Compare the agent rule, not product docs. |
| 8 | Did our receipts skill get worse across repeated runs? | skill-eval-suite | Measure the skill, not docs usability. |
| 9 | Add an llms.txt index to our docs. | existing docs authoring workflow | Don't start a paired eval unless asked about task success. |

Dry run, 2026-12-16: 9/9 manual routing decisions matched the expected owner when comparing descriptions. A local synthetic CSV check accepted the quoted comma and rejected the unquoted variant. No live agent triggering or docs before/after model run.
