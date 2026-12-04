"""Compare ED2D baseline (A) with V-MAD (D: forced, E: abstention) on the same claims.

Writes results.md (tables) and risk_coverage.png.

Systems / selection scores for risk-coverage curves:
  A  ED2D            confidence = |Affirmative - Negative| judge score margin; tie = wrong
  D  V-MAD forced    verdict = REAL if p_true >= 50 else FAKE
     plain-threshold confidence = |p_true - 50|           (the proposal's baseline)
     evidence-aware score       = decisive_frac + 0.1*|p_true-50|/50
                                  (share of atomic facts the evidence settles,
                                   tie-broken by judge confidence)
  E  V-MAD + abstain judge may say INSUFFICIENT -> abstain (one operating point)

Usage: python vmad/analyze.py --A runs/A_subset.jsonl --V runs/V_vmad.jsonl --outdir report
"""
import argparse
import json
from math import comb
from pathlib import Path

import matplotlib
import numpy as np

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402


def load(p):
    return {r["id"]: r for r in (json.loads(l) for l in open(p) if l.strip())}


def metrics(gold, pred):
    gold, pred = np.array(gold), np.array(pred)
    acc = float((gold == pred).mean())
    f1s = []
    for pos in ("FAKE", "REAL"):
        tp = ((gold == pos) & (pred == pos)).sum()
        fp = ((gold != pos) & (pred == pos)).sum()
        fn = ((gold == pos) & (pred != pos)).sum()
        p = tp / (tp + fp) if tp + fp else 0
        r = tp / (tp + fn) if tp + fn else 0
        f1s.append(2 * p * r / (p + r) if p + r else 0)
    return acc, float(np.mean(f1s))


def boot_ci(correct, B=2000):
    rng = np.random.default_rng(0)
    c = np.asarray(correct, float)
    s = [c[rng.integers(0, len(c), len(c))].mean() for _ in range(B)]
    return np.percentile(s, [2.5, 97.5])


def mcnemar_exact(a_ok, b_ok):
    b = sum(x and not y for x, y in zip(a_ok, b_ok))
    c = sum(y and not x for x, y in zip(a_ok, b_ok))
    n = b + c
    if n == 0:
        return b, c, 1.0
    p = 2 * sum(comb(n, k) for k in range(0, min(b, c) + 1)) / 2 ** n
    return b, c, min(1.0, p)


def rc_curve(correct, score):
    order = np.argsort(-np.asarray(score, float), kind="stable")
    c = np.asarray(correct, float)[order]
    k = np.arange(1, len(c) + 1)
    risk = np.cumsum(1 - c) / k
    cov = k / len(c)
    return cov, risk, float(risk.mean())   # AURC = mean risk over all coverage levels


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--A", required=True)
    ap.add_argument("--V", required=True)
    ap.add_argument("--outdir", default="report")
    a = ap.parse_args()
    A, V = load(a.A), load(a.V)
    ids = sorted(set(A) & set(V))
    n = len(ids)
    gold = [V[i]["gold"] for i in ids]
    out = Path(a.outdir)
    out.mkdir(parents=True, exist_ok=True)

    predA = [A[i]["verdict"] for i in ids]
    predD = [V[i]["forced_verdict"] for i in ids]
    predE = [V[i]["verdict"] for i in ids]
    okA = [g == p for g, p in zip(gold, predA)]
    okD = [g == p for g, p in zip(gold, predD)]
    accA, f1A = metrics(gold, predA)
    accD, f1D = metrics(gold, predD)
    ciA, ciD = boot_ci(okA), boot_ci(okD)
    tiesA = predA.count("UNCERTAIN")

    ans = [(g, p) for g, p in zip(gold, predE) if p != "INSUFFICIENT"]
    covE = len(ans) / n
    errE = (sum(g != p for g, p in ans) / len(ans)) if ans else float("nan")
    accE_ans = 1 - errE if ans else float("nan")
    confE = sum(g != p for g, p in ans)  # confident errors E
    b, c, p_mc = mcnemar_exact(okA, okD)

    pA = [V[i]["judge"]["p_true"] for i in ids]
    marginA = [abs(A[i]["scores"]["Affirmative"] - A[i]["scores"]["Negative"]) for i in ids]
    plain = [abs(p - 50) for p in pA]
    evid = [V[i]["decisive_frac"] + 0.1 * abs(V[i]["judge"]["p_true"] - 50) / 50 for i in ids]
    curves = {
        "A  ED2D, score-margin threshold": rc_curve(okA, marginA),
        "D  V-MAD, plain confidence threshold": rc_curve(okD, plain),
        "D  V-MAD, evidence-aware abstention": rc_curve(okD, evid),
    }

    def mean(key, recs):
        v = [r[key] for r in recs if r.get(key) is not None]
        return float(np.mean(v)) if v else float("nan")

    recA, recV = [A[i] for i in ids], [V[i] for i in ids]
    tokA = mean("prompt_tokens", recA) + mean("completion_tokens", recA)
    tokV = mean("prompt_tokens", recV) + mean("completion_tokens", recV)

    # ---- plot
    fig, ax = plt.subplots(figsize=(6, 4.2), dpi=160)
    styles = ["-", "--", "-"]
    colors = ["#888888", "#2a7fbf", "#d1495b"]
    for (name, (cov, risk, aurc)), ls, col in zip(curves.items(), styles, colors):
        ax.plot(cov, risk, ls, color=col, lw=2, label=f"{name} (AURC {aurc:.3f})")
    if ans:
        ax.scatter([covE], [errE], color="#d1495b", marker="*", s=180, zorder=5,
                   label=f"E  judge abstains (cov {covE:.0%}, risk {errE:.0%})")
    ax.set_xlabel("Coverage (share of claims answered)")
    ax.set_ylabel("Risk (error rate on answered claims)")
    ax.set_title(f"Risk vs coverage, Snopes25 subset (n={n})")
    ax.set_xlim(0, 1.02)
    ax.set_ylim(0, max(0.6, max(max(r) for _, r, _ in curves.values()) + 0.05))
    ax.grid(alpha=0.3)
    ax.legend(fontsize=7, loc="upper left")
    fig.tight_layout()
    fig.savefig(out / "risk_coverage.png")

    # ---- tables
    pct = lambda x: f"{100 * x:.1f}%"
    lines = [
        f"# Preliminary results (n = {n} Snopes25 claims: "
        f"{gold.count('FAKE')} FAKE, {gold.count('REAL')} REAL)", "",
        "Model: Qwen2.5-14B-Instruct (local vLLM) for every agent. Same claims for all systems.", "",
        "## Detection", "",
        "| System | Coverage | Accuracy (95% CI) | Macro-F1 | Confident errors | Tokens / claim | Seconds / claim |",
        "|---|---|---|---|---|---|---|",
        f"| A ED2D (Wikipedia, binary; tie = wrong) | 100% | {pct(accA)} [{pct(ciA[0])}, {pct(ciA[1])}] | "
        f"{pct(f1A)} | {n - sum(okA) - tiesA} (+{tiesA} ties) | {tokA:,.0f} | {mean('seconds', recA):.0f} |",
        f"| D V-MAD forced verdict | 100% | {pct(accD)} [{pct(ciD[0])}, {pct(ciD[1])}] | {pct(f1D)} | "
        f"{n - sum(okD)} | {tokV:,.0f} | {mean('seconds', recV):.0f} |",
        f"| E V-MAD + abstention | {pct(covE)} | {pct(accE_ans)} on answered | – | {confE} | "
        f"{tokV:,.0f} | {mean('seconds', recV):.0f} |",
        "",
        f"McNemar exact test A vs D: A-only correct {b}, D-only correct {c}, p = {p_mc:.3f}.", "",
        "## Selective prediction (risk vs coverage)", "",
        "| Curve | AURC (lower is better) | Risk at 80% coverage | Risk at 50% coverage |",
        "|---|---|---|---|",
    ]
    for name, (cov, risk, aurc) in curves.items():
        r80 = risk[max(0, int(np.ceil(0.8 * n)) - 1)]
        r50 = risk[max(0, int(np.ceil(0.5 * n)) - 1)]
        lines.append(f"| {name} | {aurc:.3f} | {pct(r80)} | {pct(r50)} |")
    lines += [
        "", "![risk vs coverage](risk_coverage.png)", "",
        "## Reliability (V-MAD)", "",
        f"- Evidence snippets per claim: {mean('n_evidence', recV):.1f} "
        f"from {mean('n_domains', recV):.1f} distinct domains; fact-check pages blocked per claim: "
        f"{mean('n_blocked', recV):.1f}",
        f"- Share of atomic facts settled by evidence (decisive): {pct(mean('decisive_frac', recV))}",
        f"- Debater assertions not supported by evidence (unsupported-claim rate): "
        f"{pct(mean('unsupported_rate', recV))}",
        f"- Abstention rate (E): {pct(1 - covE)}",
        f"- Web-search failures per claim: {mean('search_errors', recV):.2f}",
        "", "## Caveats", "",
        f"- n = {n}: confidence intervals are wide; treat as a feasibility result.",
        "- Web search is not restricted to pages published before each claim; later news "
        "coverage of the debunk may leak in despite the fact-check-site block list.",
        "- A uses the public D2D repo with simplified prompts and Qwen2.5-14B, not the paper's GPT-4o setup.",
        "- V-MAD here is a lean single-round version (~6 LLM calls); the full design has more rounds.",
    ]
    (out / "results.md").write_text("\n".join(lines))
    print("\n".join(lines))


if __name__ == "__main__":
    main()
