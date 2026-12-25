# capture-taste

An agent skill that turns accepted vs. rejected examples into a scoped `taste.md` that survives the next fresh session, applies only matching preferences to a fresh brief without overriding explicit `voice-to-brief` constraints, and audits drafts with a no-rewrite honest review gate.

## Why rejections, not manifestos

Most people struggle to describe their aesthetic from scratch, yet they can inspect five versions, pick the one they would put their name on, and state in one sentence why each rejected version lost.

## What it does

1. **Capture:** Compares ~5 versions (or accepted/rejected pairs), logs a concrete 1-sentence reason per rejection, and assigns an explicit scope:
   - `project:<slug>` — concrete props or one-off assets (e.g., *"Use a shallow brass dabara"* belongs to `project:coffee-mockups`).
   - `domain:<slug>` — medium-level craft rules (e.g., `domain:product-mockups`).
   - `global` — cross-project voice/clarity rules confirmed across >=2 projects or explicitly approved by the user.
2. **Synthesize:** Periodically reads `taste.md` and `swipe/` to surface unwritten rules for explicit approval.
3. **Apply:** Filters `taste.md` by active scope and applies matching preferences to a fresh brief while keeping every explicit `voice-to-brief` constraint (exact values, negations, keep/do-not-touch items, stop points) intact. Conflicts yield visibly to the brief.
4. **Honest review gate:** Separate editor pass returning `PASS`, `FIX`, or `START OVER`, exact quoted misses, rule IDs, and **no rewrite**.

## Verification

```bash
python3 -m unittest evals/test_taste_check.py -v
```

See `examples/coffee-mockups-worked-example.md` for a full worked example (including the shallow brass dabara scope test and a small-team verifiable improvement metric).
