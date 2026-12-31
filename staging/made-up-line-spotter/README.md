# made-up-line-spotter

An agent skill that checks an AI answer against your own notes, one line at a time.

AI answers can sound confident and still include lines that were never in your notes. This skill splits the answer into single claims and marks each one **in the notes** (with the matching note line quoted), **not in the notes**, or **contradicts the notes** (with both quoted). Then it lists what to check by hand, most important first, and gives a short tally.

It only uses the notes or sources you paste. It never uses outside knowledge to say a line is true. "Not in the notes" means your notes don't say it, not that it is false.

## Example

You paste a weekly update written by AI and the notes it came from. The skill replies:

```
2. "We closed 12 support tickets this week."
   Mark: contradicts the notes
   Answer says: "We closed 12 support tickets this week."
   Notes say: "Tue: export bug fixed by Sam. Closed 9 support tickets."
```

The full before and after is in [examples/before-after.md](examples/before-after.md).

## Optional helper

If you have Python 3.8 or later, a small script splits the answer into rough claims and suggests note lines that share words with each claim:

    python scripts/spot_lines.py --answer examples/answer.txt --notes examples/notes.txt

Its output is a hint, not a verdict. It compares words only and never marks a claim. Add `--json` for machine-readable output.

## Install

    npx skills add skill-smith/made-up-line-spotter

Then paste an AI answer and your notes, and ask: "Check this answer against my notes."

## Learn more

This skill follows Lesson 3 of the free AI basics course, [Get answers you can check](https://learn.caffeinity.com/ai-basics/answers-you-can-check/): make the answer show its working, and write the page number from your notes beside each line.

## When to use something else

- To find out whether a claim is true in the world, with dated public sources: [research-brief](https://skillsmith.tech/research-brief/).
- To get help writing the weekly update itself: weekly-update-coach.
- To write a clearer prompt before you ask: five-line-prompt.
- To check text for private details before pasting it: paste-safety-check.
- To learn what retrieval (RAG) means: rag-plain-english.

## Status

0.1.0. The helper's 23 tests pass. The trigger cases in `evals/trigger_cases.json` were routed by hand, not run live.

## License

MIT-0
