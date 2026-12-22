# eval-agent-docs

Test whether coding agents can follow the docs for a real API, CLI or SDK task. The skill returns a paired case and a report that distinguishes finding the page, following it, and passing an output check.

The method is inspired by [Supabase's docs experiment](https://supabase.com/blog/are-supabase-docs-agent-friendly) and [Supabase Evals](https://github.com/supabase/evals), surfaced in the supplied Supabase AEO notes. This adapts the docs-evaluation practice, not the notes' rankings, marketing claims, or traffic figures. Not an official Supabase skill.

**Boundary:** product-documentation task completion, not buyer-answer visibility, tests of agent instructions, or generic skill evaluations. No paid runner is required to prepare a case or dry-run its checker. Live agent results are reported only if the agent ran.
