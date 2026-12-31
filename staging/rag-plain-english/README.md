# rag-plain-english

A beginner skill that explains the open-book way [RAG] in plain English, one question at a time.

Most explanations of RAG are written for developers. This skill uses one everyday picture instead: a closed-book quiz, where the chat app answers from memory and may guess, versus an open-book binder, where it looks up your pages first, answers from them, and points to the page. Then it walks you through a small try with your own notes in a normal chat app, and ends with three quick questions to check you got it. No code needed.

## Example

You say:

    What is RAG? I'm not technical.

It starts by asking what you already think, then gives the picture in a few short lines, then asks you to paste 2-3 short notes and try one question twice: once with no notes, once with the notes and "Answer only from these notes and say which note." You compare the two answers together. See [examples/worked-lesson.md](examples/worked-lesson.md).

## What it does

1. Checks what you already know.
2. Explains closed book vs open book in 3-4 short lines.
3. Runs the exercise from [references/exercise-sheet.md](references/exercise-sheet.md) with your own notes.
4. Compares the two answers with you.
5. Asks a 3-question self-check ([references/self-check-answers.md](references/self-check-answers.md)).

The full script is in [references/lesson-script.md](references/lesson-script.md).

## Learn more

- [Lesson 1: What the model does with your words](https://learn.caffeinity.com/ai-basics/what-the-model-does/)
- [Lesson 3: Get answers you can check](https://learn.caffeinity.com/ai-basics/answers-you-can-check/)

## When to use something else

- To check an answer you already got against your notes, use made-up-line-spotter.
- To learn some other topic from zero, use [Topic Primer](https://skillsmith.tech/topic-primer/).

## Install

    npx skills add skill-smith/rag-plain-english

## Status

0.1.0. The trigger cases in `evals/trigger_cases.json` were routed by hand, not run live. Not yet tried with a real beginner.

## License

MIT-0
