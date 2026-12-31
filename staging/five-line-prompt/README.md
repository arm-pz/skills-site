# five-line-prompt

A beginner-friendly agent skill that turns a rough request, like "write something about our sale", into one prompt you can paste into ChatGPT, Claude or Gemini.

When you type a short request, the chat app answers it exactly as typed and quietly guesses the parts you left out: who it is for, how long it should be, what to leave out. This skill helps you fill those parts in yourself, using the five lines from Lesson 2 of the free AI basics course.

## The five lines

1. **Job**: what to make.
2. **Material**: what it should work from, such as notes you paste in.
3. **Reader**: who it is for.
4. **Shape**: how long or how many parts, with a number, like "3 bullet points" or "under 100 words".
5. **Don'ts**: what to avoid, or what must stay exactly as you wrote it.

The skill keeps what your request already says, asks only about the missing lines, one short question at a time, and never makes up your facts. If you skip a line, it writes `[fill in]` instead of guessing.

## Example

You type:

    write something about our sale

After a few short questions, you get:

    Job: Write a short email about our sale.
    Material: The sale notes I paste below.
    Reader: Our regular customers.
    Shape: Under 100 words.
    Don'ts: [fill in]

The full walk-through is in [examples/sale-email-before-after.md](examples/sale-email-before-after.md).

## Install

    npx skills add skill-smith/five-line-prompt

Then tell your assistant something like "help me turn this into a good prompt: write something about our sale".

## Optional checker

    python scripts/check_five_lines.py prompt.txt

It checks that a prompt has all five lines and that Shape has a number. It needs Python 3.8 or later and nothing else. Exit codes: 0 pass, 1 a problem, 2 the file could not be read.

## Learn more

- Lesson 2, Say the job in a prompt: https://learn.caffeinity.com/ai-basics/say-the-job/
- If you spoke a long, messy request out loud, [voice-to-brief](https://github.com/skill-smith/voice-to-brief) turns it into one clean prompt instead.

## Status

0.1.0. The checker's 14 tests pass. The trigger cases in `evals/trigger_cases.json` were routed by hand, not run live.

## License

MIT-0
