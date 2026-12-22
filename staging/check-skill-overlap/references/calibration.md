# Calibration

Open this before changing `--overlap` or `--duplicate`, or when a verdict looks wrong.

## How the score works

`score = (cosine + coverage) / 2`, using each skill's name (counted twice) plus its description, after stopwords are dropped and words are lightly stemmed.

- **cosine** is TF-IDF cosine similarity. It rewards two texts that share rare words in similar proportions. On its own it under-scores a short idea against a long description that covers it.
- **coverage** is the idf-weighted share of the candidate's vocabulary that the neighbour also uses. It fixes that short-idea problem, but it over-scores one-line ideas that share a single distinctive noun with a large skill.

Coverage was added after cosine alone scored a close paraphrase of draft-skill at 0.27 and called it `new`. The overlap cut-off moved from 0.30 to 0.25 after this skill's own SKILL.md scored 0.25 against prompts-to-workflow, prompts-to-skill and draft-skill. Those are real neighbours, and `new` was the wrong answer.

## Run of 2026-12-15

The index held 875 skills: skillsmith 99, caffeinity-skills 105, anthropic 20, openai-plugins 566, openai-skills 44, google-gemini-cli 23, installed-claude 17, installed-agents 0. Defaults were overlap 0.25 and duplicate 0.55. Each "Expected" value was written down before the run.

| Candidate (stdin) | Expected | Got | Top neighbour (score) |
| --- | --- | --- | --- |
| Create a new agent skill from a rough idea: confirm what it is for, check overlap with the skills already installed, write the SKILL.md and validate it before handoff. | overlaps | overlaps | skillsmith/draft-skill (0.384) |
| Write a new skill from scratch for me. | overlaps | overlaps | openai-plugins/model-audit-tieout (0.451) |
| Extract tables and text from PDF documents, merge and split PDFs, and fill in PDF forms. | duplicate | duplicate | anthropic/pdf (0.64) |
| Help me fill out a PDF form. | duplicate | duplicate | anthropic/pdf (0.571) |
| Design distinctive production-grade frontend interfaces with bold typography and avoid generic AI aesthetics. | overlaps | overlaps | anthropic/frontend-design (0.431) |
| Write cold outreach emails and follow-up sequences to prospects. | overlaps | overlaps | skillsmith/cold-email-ops (0.321) |
| Audit a website's SEO: crawl the pages, check titles, meta descriptions, headings and broken links, and list fixes. | duplicate | duplicate | skillsmith/seo-crawl (0.612) |
| Cut a talking-head video into vertical reels with captions. | duplicate | duplicate | skillsmith/refine-talking-reels (0.708) |
| Plan a sourdough baking schedule around starter feeding times and oven availability. | new | new | skillsmith/study-system (0.171) |
| Estimate quarterly self-employment taxes for a freelancer in Portugal. | new | new | openai-plugins/market-sizing (0.117) |
| Prompting guide for OpenAI GPT-6.3 Astra: how to write prompts, reasoning effort settings and tool use for the new model. | new | overlaps | anthropic/claude-api (0.282) |

The run had 10 of 11 cases as expected. The one miss was the Astra prompting guide: it came back `overlaps` against Anthropic's claude-api. The cost of that miss is a boundary line ("not for calling the Claude API"), not a blocked skill.

## Known blind spots

- **Same job, different words.** No embeddings are used, so a skill described with different words can score under 0.25. Read the top three neighbours before you trust `new`.
- **One-word ideas.** Treat a candidate under about 15 words as a hint, not a verdict.
- **Shifting baseline.** Scores move a little whenever the index grows, because idf changes. Re-run this table after adding a source, and only move a threshold when a case on the wrong side of it shows why.
