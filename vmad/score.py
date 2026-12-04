"""Score a run_batch.py JSONL file.

Ties: the repo's judge returns UNCERTAIN when Affirmative == Negative. ED2D as
published is binary, so the headline numbers use the STRICT rule: UNCERTAIN counts
as wrong and stays in the denominator. Ties are reported separately, plus accuracy
on answered (non-tie) claims for reference.

Positive class for precision/recall = FAKE.

Usage: python vmad/score.py runs/A_baseline.jsonl [--expected 448]
"""
import argparse
import json

import numpy as np


def prf(gold, pred, pos):
    tp = sum(g == pos and p == pos for g, p in zip(gold, pred))
    fp = sum(g != pos and p == pos for g, p in zip(gold, pred))
    fn = sum(g == pos and p != pos for g, p in zip(gold, pred))
    p = tp / (tp + fp) if tp + fp else 0.0
    r = tp / (tp + fn) if tp + fn else 0.0
    f = 2 * p * r / (p + r) if p + r else 0.0
    return p, r, f


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("jsonl")
    ap.add_argument("--expected", type=int, default=448)
    ap.add_argument("--boot", type=int, default=2000)
    a = ap.parse_args()

    recs = [json.loads(l) for l in open(a.jsonl) if l.strip()]
    gold = [r["gold"] for r in recs]
    pred = [r["verdict"] for r in recs]
    n = len(recs)
    correct = np.array([g == p for g, p in zip(gold, pred)], dtype=float)
    ties = sum(p == "UNCERTAIN" for p in pred)

    pf, rf, ff = prf(gold, pred, "FAKE")
    pr, rr, fr = prf(gold, pred, "REAL")
    rng = np.random.default_rng(0)
    boot = [correct[rng.integers(0, n, n)].mean() for _ in range(a.boot)]
    lo, hi = np.percentile(boot, [2.5, 97.5])
    answered = [c for c, p in zip(correct, pred) if p != "UNCERTAIN"]

    print(f"file: {a.jsonl}")
    if n != a.expected:
        print(f"⚠️  {n} of {a.expected} claims scored — results are partial")
    print(f"claims           {n}  (gold FAKE {gold.count('FAKE')}, REAL {gold.count('REAL')})")
    print(f"accuracy         {correct.mean():.2%}  95% CI [{lo:.2%}, {hi:.2%}]  (strict: tie = wrong)")
    print(f"macro-F1         {(ff + fr) / 2:.2%}")
    print(f"FAKE  P/R/F1     {pf:.2%} / {rf:.2%} / {ff:.2%}")
    print(f"REAL  P/R/F1     {pr:.2%} / {rr:.2%} / {fr:.2%}")
    print(f"ties (UNCERTAIN) {ties}  ({ties / n:.1%})")
    if answered:
        print(f"acc on answered  {np.mean(answered):.2%}  ({len(answered)} claims)")
    print(f"wrong: {int(n - correct.sum() - ties)} confident errors "
          f"(FAKE→REAL {sum(g=='FAKE' and p=='REAL' for g,p in zip(gold,pred))}, "
          f"REAL→FAKE {sum(g=='REAL' and p=='FAKE' for g,p in zip(gold,pred))})")
    sec = [r["seconds"] for r in recs]
    tok = [r["prompt_tokens"] + r["completion_tokens"] for r in recs]
    calls = [r["llm_calls"] for r in recs]
    print(f"per claim        {np.mean(sec):.0f}s wall, {np.mean(tok):,.0f} tokens, "
          f"{np.mean(calls):.1f} LLM calls")


if __name__ == "__main__":
    main()
