# weekly-update-coach

A beginner-friendly agent skill that helps you turn your own messy weekly notes into a short update you can send, and shows you how to do it yourself next week.

You paste your notes. It asks who will read the update (your boss, your team or a client) and how long it should be, one question at a time. Then it drafts the update under **Done**, **Next** and **Blocked or need help**. Every number, date and name stays exactly as you wrote it. Anything your notes don't say is marked `[not in your notes — check]` instead of being made up.

## Why

Built-in learning modes in chat apps focus on schoolwork. This skill is guided practice built around a real weekly work task: the Friday update.

## Example

Messy notes in, checked update out:

```
$ python scripts/check_update.py --notes examples/weekly-notes.txt --draft examples/update-good.txt
PASS  weekly update check
  OK    every number and date in the draft is in the notes
  The check reads numbers and dates only. Read the names and the meaning yourself.
```

If a draft changes "3 customers" to "5", the checker says so. See the full before and after in [examples/worked-example.md](examples/worked-example.md).

## Try it

After installing, paste your weekly notes and say:

> Help me turn these notes into my weekly update.

## Install

    npx skills add skill-smith/weekly-update-coach

The checker needs Python 3.8 or later and nothing else. Add `--json` for a machine-readable report. Exit codes: 0 pass, 1 a number or date in the draft is not in the notes, 2 bad input.

## Use it with these instead when

- You want a good prompt for any task, not a weekly update: **five-line-prompt**.
- You already have an AI answer and want each claim checked against your notes: **made-up-line-spotter**.
- Your update is written and only needs to sound less like AI: **straight-prose**.
- Your notes have private details you shouldn't paste: **paste-safety-check** first.

## Learn more

- [Lesson 2: Say the job in a prompt](https://learn.caffeinity.com/ai-basics/say-the-job/) (the 5-line order slip)
- [Lesson 3: Get answers you can check](https://learn.caffeinity.com/ai-basics/answers-you-can-check/) (mark what isn't in the notes)

From the free beginner course at [learn.caffeinity.com](https://learn.caffeinity.com/ai-basics/).

## Status

0.1.0. The checker's 17 tests pass. The trigger cases in `evals/trigger_cases.json` were routed by hand, not run live. Not yet tried in a live chat with a beginner.

## License

MIT-0
