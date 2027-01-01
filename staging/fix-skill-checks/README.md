# fix-skill-checks

An open-source [Skillsmith](https://skillsmith.tech/) skill for reviewing NVIDIA SkillEvaluator Tier 1 reports. Trace findings to the files and lines that triggered them, make authorized repairs, and compare the results of a rerun. Missing coverage stays visible.

## Install

```sh
npx skills add skill-smith/fix-skill-checks
```

## Try it

Give your agent a skill folder and a local Tier 1 JSON report.

> Use fix-skill-checks to audit this report against the skill folder. Explain each finding, flag missing checks and propose the smallest changes. Wait for approval before editing.

After approved repairs, rerun the same checks with comparable settings. The Python helper can also inspect existing reports directly from the repository root.

```sh
python scripts/triage.py audit report.json
python scripts/triage.py compare before.json after.json
```

A finding that disappears still needs verification. A static pass cannot establish how a skill behaves at runtime. See [the full instructions](SKILL.md).

## Test

```sh
python -I tests/test_triage.py
```

The [test fixtures](tests/fixtures/README.md) are synthetic reconstructions, not live scan results.

Originally merged in [caffeinity-skills #60](https://github.com/arm-pz/caffeinity-skills/pull/60). MIT licensed.
