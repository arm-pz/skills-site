---
name: check-skill-overlap
description: Checks a proposed agent skill (an idea, a pasted post, a draft description or a SKILL.md) against the published catalogs before anyone drafts it, and returns a verdict of new, overlaps or duplicate as JSON, with the closest existing skills, their scores and links. Searches the Skillsmith catalog, caffeinity-skills, the official Anthropic, OpenAI and Google Gemini CLI skill repos and the locally installed skills, using a cached, free, deterministic index with no model or API key. Use when someone is about to write a new skill, when an autopilot or batch needs to drop duplicates, or whenever someone asks whether a skill like this already exists, if anyone has built this, or what the nearest existing skills are, even if they never say overlap. Not for drafting the skill (use draft-skill or prompts-to-skill), fixing overlap between skills already installed (use tune-skill), or making a published skill easier to find (use findable).
---

# Check skill overlap

Answers one question before drafting starts: does a skill like this already exist somewhere people install skills from? draft-skill and prompts-to-skill only compare against what is installed on the machine running them. On a fresh runner nothing is installed, so on their own they let every duplicate through.

## Run it

    python scripts/overlap.py check <SKILL.md | skill folder | ->

Pass `-` to read an idea, a draft description or a pasted article from stdin. Send only what the skill would do, in one or two plain sentences ("turns meeting notes into Jira tickets"). Leave out the user's question and any names of catalogs or vendors, because their words count toward the score: "is there already a skill… check OpenAI's repos too" scores against unrelated OpenAI skills. The first run clones the sources and builds the index, which takes about a minute. After that the index is reused for 24 hours (`--max-age-hours`). Run `python scripts/overlap.py build` to rebuild it on purpose.

The script prints one JSON object and sets the exit code, so a pipeline can branch without parsing prose. `0` means new, `10` overlaps, `20` duplicate and `1` an error.

When you check a skill that is already published, add `--ignore <its-name>` so it does not match itself.

## Read the verdict

| Verdict | Rule | What to do |
| --- | --- | --- |
| `duplicate` | an existing skill has the same name, or a score of 0.55 or more | Stop. Do not draft. Report the neighbour and its link. In an autopilot, send it to the digest. |
| `overlaps` | best score from 0.25 up to 0.55 | Open the top neighbours' SKILL.md files and write the boundary: one line on what the new skill owns that they do not, and one "Not for … (use X)" line. Hand both to the drafting skill. If you cannot write a real boundary, treat it as a duplicate. |
| `new` | best score below 0.25 | Go ahead. Still pass the top two neighbours to the drafting skill as siblings to read. |

The score is the mean of TF-IDF cosine and coverage, meaning how much of the candidate's vocabulary the neighbour also uses. It measures shared wording, not meaning. That has three consequences:

- **A paraphrase can score low.** A skill that does the same job in different words can come back `overlaps` or even `new`. Read the top three neighbours yourself before trusting `new` on a short idea.
- **A short idea can score high.** "fill out a PDF form" scores 0.57 against Anthropic's `pdf`. That is right here, but a one-line idea that shares a common noun with a big skill can trip `duplicate`. Before stopping an idea that is under about 15 words, read the neighbour's description.
- **Thresholds are flags, not proof.** `--overlap` and `--duplicate` move the cut-offs. Calibration and known misses are in `references/calibration.md`. Read it before changing a threshold.

## Sources

`references/sources.json` lists where the check looks. Each source has a type: `skills_json` (Skillsmith's catalog), `discovery` (an agentskills.io index), `git` (a public repo that is shallow-cloned, with every SKILL.md read) or `local` (installed skill folders). Add or remove entries there and leave the script alone. A source that fails is reported in `index.sources` with its error and skipped, and the check runs on the rest. Always say in your report which sources failed, because a `new` verdict from an index missing Anthropic's repo is not a `new` verdict.

The Google entry is the Gemini CLI repo, minus its test data and examples. Google publishes no dedicated public skills catalog that this skill knows of.

## Report

Give the verdict, the reason line, and the top three neighbours with source, score and link. If the verdict is overlaps, add the boundary you wrote. Also list any failed sources. In an automated run, the JSON is the report. Pass it on as it is.

## Hand off

- `new` or `overlaps` goes to **draft-skill**, or to **prompts-to-skill** for a batch of prompts, together with the neighbours to read as siblings.
- Overlap between two skills that both already exist goes to **tune-skill**.
