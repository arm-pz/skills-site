# job-feed

Front door for the land-a-job workflow. It finds and filters live postings, then hands the keepers to recruiter-lens and applicant-kit.

## What it does
1. Queries the Firecrawl job feed once, keeping each posting's readability rank and provider.
2. Drops duplicates by company, title and URL (keeps the better-ranked copy).
3. Filters to your lanes and location rules, drops unreadable postings and anything on the seen list.
4. Runs recruiter-lens on each survivor against your resume: one line on why it fits, one on what is missing.
5. Hands each keeper to applicant-kit with the full posting text for a tailored draft.
6. Stops. Nothing is applied to or sent without your yes.

## Inputs
Role keywords, your lanes (for example AI engineering and agent infra; Europe remote team lead; AI ops and automation at agencies), location rules (for example remote; India hybrid or onsite; US onsite with a tailored draft), how many to return (default 5), optional seen list.

## Install
Clone [skill-smith/job-feed](https://github.com/skill-smith/job-feed) and copy it into your agent's skills folder as `job-feed/`:

    git clone https://github.com/skill-smith/job-feed ~/.claude/skills/job-feed

Requires the recruiter-lens and applicant-kit skills and Firecrawl access.

## Status
Not tested against the live feed yet. Handoff format to recruiter-lens and applicant-kit not yet verified.

## License
MIT
