#!/usr/bin/env python3
"""Deterministic numbers for eval-hillclimb. Standard library only, no model, no network.

Results files are JSON Lines, one row per case per repetition:
    {"case": "t07", "rep": 1, "score": 1.0, "error": null, "stop_reason": "end_turn"}
score is 0..1 (pass/fail or a judge score scaled to 0..1). error and stop_reason are optional.

Commands
    split CASES.jsonl [--test-frac 0.3] [--seed 7]      -> {"train": [...], "test": [...]}
    summary RESULTS.jsonl [--split split.json]          -> score, 95% interval, noise floor, plumbing, headroom
    agree GRADE_A.jsonl GRADE_B.jsonl                   -> how often the grader changed its verdict on the same output
    compare BASE.jsonl CAND.jsonl --split split.json    -> keep / revert / flat, by the round rule
                                                           (BASE is the last kept version; errored, cut-off or
                                                           missing candidate cases, or too few cases, revert)

Exit codes: 0 ok (compare: keep), 10 compare: revert, 20 compare: flat, 1 error.
"""
import argparse
import json
import math
import random
import sys
from collections import defaultdict

Z = 1.96
TRUNCATED = {"max_tokens", "length", "max_output_tokens"}


def read_jsonl(path):
    rows = []
    with open(path, encoding="utf-8") as fh:
        for n, line in enumerate(fh, 1):
            line = line.strip()
            if not line:
                continue
            try:
                rows.append(json.loads(line))
            except json.JSONDecodeError as exc:
                raise SystemExit(f"{path}:{n}: not JSON ({exc})")
    return rows


def case_means(rows, keep=None):
    by_case = defaultdict(list)
    for r in rows:
        if r.get("error"):
            continue
        cid = str(r["case"])
        if keep is not None and cid not in keep:
            continue
        by_case[cid].append(float(r["score"]))
    return {c: sum(v) / len(v) for c, v in by_case.items()}


def mean_ci(values):
    n = len(values)
    if n == 0:
        return None, None, None
    m = sum(values) / n
    if n == 1:
        return m, None, None
    var = sum((v - m) ** 2 for v in values) / (n - 1)
    half = Z * math.sqrt(var / n)
    if half == 0 and 0 < m < 1:
        half = Z * math.sqrt(m * (1 - m) / n)
    return m, half, n


def load_split(path):
    if not path:
        return None
    with open(path, encoding="utf-8") as fh:
        s = json.load(fh)
    return {"train": set(map(str, s["train"])), "test": set(map(str, s["test"]))}


def cmd_split(a):
    ids = [str(r["id"]) for r in read_jsonl(a.cases)]
    if len(set(ids)) != len(ids):
        raise SystemExit("case ids are not unique")
    if not 0 < a.test_frac < 1:
        raise SystemExit("--test-frac must be between 0 and 1")
    if len(ids) < 2:
        raise SystemExit("need at least 2 cases to split")
    rng = random.Random(a.seed)
    shuffled = sorted(ids)
    rng.shuffle(shuffled)
    k = min(len(ids) - 1, max(1, round(len(ids) * a.test_frac)))
    out = {"seed": a.seed, "test_frac": a.test_frac,
           "train": sorted(shuffled[k:]), "test": sorted(shuffled[:k])}
    print(json.dumps(out, indent=2))
    return 0


def subset_summary(rows, keep=None):
    picked = [r for r in rows if keep is None or str(r["case"]) in keep]
    errors = sum(1 for r in picked if r.get("error"))
    truncated = sum(1 for r in picked if r.get("stop_reason") in TRUNCATED)
    means = case_means(picked)
    m, half, n = mean_ci(list(means.values()))
    scores = defaultdict(list)
    for r in picked:
        if not r.get("error"):
            scores[str(r["case"])].append(float(r["score"]))
    flips = sum(1 for v in scores.values() if len(v) > 1 and max(v) != min(v))
    out = {"cases": n or 0, "rows": len(picked), "score": None if m is None else round(m, 4),
           "ci95_half_width": None if half is None else round(half, 4),
           "noise_floor": None if half is None else round(half, 4),
           "cases_that_flip_between_reps": flips,
           "plumbing": {"errors": errors, "truncated": truncated}}
    warnings = []
    if errors or truncated:
        warnings.append("plumbing: fix errored or cut-off rows before reading the score as model behaviour")
    if m is not None and m >= 0.95:
        warnings.append("headroom: baseline is at or above 95%; aim at cost or latency instead of quality, or add harder cases")
    if n and n < 15:
        warnings.append("small set: under 15 cases, one flaky case moves the score a lot")
    out["warnings"] = warnings
    return out


def cmd_summary(a):
    rows = read_jsonl(a.results)
    split = load_split(a.split)
    out = {"all": subset_summary(rows)}
    if split:
        out["train"] = subset_summary(rows, split["train"])
        out["test"] = subset_summary(rows, split["test"])
    print(json.dumps(out, indent=2))
    return 0


def cmd_agree(a):
    def verdicts(path):
        return {(str(r["case"]), r.get("rep", 1)): float(r["score"]) for r in read_jsonl(path) if not r.get("error")}
    va, vb = verdicts(a.first), verdicts(a.second)
    shared = sorted(set(va) & set(vb))
    if not shared:
        raise SystemExit("no shared (case, rep) rows to compare")
    changed = [k for k in shared if abs(va[k] - vb[k]) > a.tolerance]
    rate = len(changed) / len(shared)
    out = {"compared": len(shared), "changed": len(changed), "change_rate": round(rate, 4),
           "changed_cases": sorted({k[0] for k in changed}),
           "ok": rate <= a.max_rate}
    if not out["ok"]:
        out["warning"] = "the grader gives different verdicts on the same output; tighten the rubric before any round"
    print(json.dumps(out, indent=2))
    return 0


MIN_CASES = 3


def plumbing(rows, keep):
    picked = [r for r in rows if str(r["case"]) in keep]
    return {"errors": sum(1 for r in picked if r.get("error")),
            "truncated": sum(1 for r in picked if r.get("stop_reason") in TRUNCATED),
            "scored_cases": len(case_means(picked))}


def paired_delta(base, cand, keep):
    b, c = case_means(base, keep), case_means(cand, keep)
    shared = sorted(set(b) & set(c))
    m, half, n = mean_ci([c[k] - b[k] for k in shared])
    return {"cases": len(shared), "delta": None if m is None else round(m, 4),
            "ci95_half_width": None if half is None else round(half, 4),
            "base_plumbing": plumbing(base, keep), "cand_plumbing": plumbing(cand, keep)}


def movement(d):
    if d["delta"] is None or d["ci95_half_width"] is None or d["cases"] < MIN_CASES:
        return "unknown"
    half = d["ci95_half_width"]
    if d["delta"] - half > 0:
        return "up"
    if d["delta"] + half < 0:
        return "down"
    return "flat"


def worse_plumbing(d):
    b, c = d["base_plumbing"], d["cand_plumbing"]
    return (c["errors"] + c["truncated"] > b["errors"] + b["truncated"]
            or c["scored_cases"] < b["scored_cases"])


def cmd_compare(a):
    split = load_split(a.split)
    base, cand = read_jsonl(a.base), read_jsonl(a.cand)
    train = paired_delta(base, cand, split["train"])
    test = paired_delta(base, cand, split["test"])
    mt, ms = movement(train), movement(test)
    if worse_plumbing(train) or worse_plumbing(test):
        decision, why, code = "revert", "the candidate has more errored, cut-off or missing cases than the base; fix the runner before judging the score", 10
    elif "unknown" in (mt, ms):
        decision, why, code = "revert", f"fewer than {MIN_CASES} cases scored in both runs on train or test, so no change can be called; keep the base", 10
    elif "down" in (mt, ms):
        decision, why, code = "revert", "a regression on train or test", 10
    elif mt == "up" and ms == "up":
        decision, why, code = "keep", "train and test both improved beyond noise", 0
    elif mt == "up":
        decision, why, code = "revert", "train improved but test did not: suspected overfitting", 10
    elif ms == "up":
        decision, why, code = "keep", "test improved beyond noise and train held", 0
    else:
        decision, why, code = "flat", "neither set moved beyond noise; counts toward a stall", 20
    print(json.dumps({"decision": decision, "why": why,
                      "train": dict(train, moved=mt), "test": dict(test, moved=ms)}, indent=2))
    return code


def main(argv=None):
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = p.add_subparsers(dest="cmd", required=True)
    s = sub.add_parser("split"); s.add_argument("cases"); s.add_argument("--test-frac", type=float, default=0.3); s.add_argument("--seed", type=int, default=7)
    s = sub.add_parser("summary"); s.add_argument("results"); s.add_argument("--split")
    s = sub.add_parser("agree"); s.add_argument("first"); s.add_argument("second"); s.add_argument("--tolerance", type=float, default=0.0); s.add_argument("--max-rate", type=float, default=0.05)
    s = sub.add_parser("compare"); s.add_argument("base"); s.add_argument("cand"); s.add_argument("--split", required=True)
    a = p.parse_args(argv)
    try:
        return {"split": cmd_split, "summary": cmd_summary, "agree": cmd_agree, "compare": cmd_compare}[a.cmd](a)
    except OSError as exc:
        print(json.dumps({"error": str(exc)}), file=sys.stderr)
        return 1
    except (KeyError, ValueError, TypeError) as exc:
        print(json.dumps({"error": f"bad row: {exc}"}), file=sys.stderr)
        return 1


if __name__ == "__main__":
    sys.exit(main())
