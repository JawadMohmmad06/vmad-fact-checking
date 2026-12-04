"""Final statistics for the full 448-claim run (run on the pod: needs numpy).

python vmad/full_stats.py runs/A_full.jsonl runs/V_full.jsonl runs/A_full.errors.jsonl > report_full/stats.json
Claims the baseline failed on (context overflow) count as wrong for the baseline.
"""
import json, sys, math, collections
import numpy as np

A = {json.loads(l)["id"]: json.loads(l) for l in open(sys.argv[1]) if l.strip()}
V = {json.loads(l)["id"]: json.loads(l) for l in open(sys.argv[2]) if l.strip()}
errA = [json.loads(l)["id"] for l in open(sys.argv[3]) if l.strip()] if len(sys.argv) > 3 else []
ids = sorted(V)
gold = [V[i]["gold"] for i in ids]
predA = [A[i]["verdict"] if i in A else "ERROR" for i in ids]
predD = [V[i]["forced_verdict"] for i in ids]
predE = [V[i]["verdict"] for i in ids]


def prf(g, p):
    out = {}
    for pos in ("REAL", "FAKE"):
        tp = sum(a == pos and b == pos for a, b in zip(g, p))
        fp = sum(a != pos and b == pos for a, b in zip(g, p))
        fn = sum(a == pos and b != pos for a, b in zip(g, p))
        P = tp / (tp + fp) if tp + fp else 0.0
        R = tp / (tp + fn) if tp + fn else 0.0
        out[pos] = dict(P=P, R=R, F1=2 * P * R / (P + R) if P + R else 0.0)
    out["macroF1"] = (out["REAL"]["F1"] + out["FAKE"]["F1"]) / 2
    return out


rng = np.random.default_rng(0)
B = 10000


def boot(ok):
    ok = np.asarray(ok, float)
    s = [ok[rng.integers(0, len(ok), len(ok))].mean() for _ in range(B)]
    return [float(x) for x in np.percentile(s, [2.5, 97.5])]


def system(p, abstain=False):
    ok = [a == b for a, b in zip(gold, p)]
    ans = [(a, b) for a, b in zip(gold, p) if b in ("REAL", "FAKE")]
    return dict(n=len(p), acc=float(np.mean(ok)), acc_ci=boot(ok), **prf(gold, p),
                coverage=len(ans) / len(p),
                selective_acc=(sum(a == b for a, b in ans) / len(ans)) if ans else None,
                confident_errors=sum(a != b for a, b in ans),
                abstained=sum(b == "INSUFFICIENT" for b in p),
                ties_or_uncertain=sum(b not in ("REAL", "FAKE", "INSUFFICIENT", "ERROR") for b in p),
                failed=sum(b == "ERROR" for b in p),
                confusion={f"{a}->{b}": c for (a, b), c in collections.Counter(zip(gold, p)).items()})


okA = np.array([a == b for a, b in zip(gold, predA)], float)
okD = np.array([a == b for a, b in zip(gold, predD)], float)
b = int(((okD == 1) & (okA == 0)).sum()); c = int(((okA == 1) & (okD == 0)).sum())
n = b + c
p_mc = min(1.0, 2 * sum(math.comb(n, i) for i in range(min(b, c) + 1)) / 2 ** n) if n else 1.0
d = [okD[ix].mean() - okA[ix].mean() for ix in (rng.integers(0, len(ids), len(ids)) for _ in range(B))]


def rc(ok, score):
    order = sorted(range(len(ok)), key=lambda i: -score[i])
    wrong, pts = 0, []
    for k, i in enumerate(order, 1):
        wrong += not ok[i]; pts.append((k / len(ok), wrong / k))
    return pts, float(np.mean([r for _, r in pts]))


def margin(i):
    s = A[i]["scores"] if i in A else {"Affirmative": 0, "Negative": 0}
    return abs(s.get("Affirmative", 0) - s.get("Negative", 0))


curves = {
    "A_margin": rc(list(okA), [margin(i) for i in ids]),
    "D_confidence": rc(list(okD), [abs(V[i]["judge"]["p_true"] - 50) for i in ids]),
    "D_evidence": rc(list(okD), [V[i]["decisive_frac"] + 0.1 * abs(V[i]["judge"]["p_true"] - 50) / 50 for i in ids]),
}
toks = lambda R: float(np.mean([r["prompt_tokens"] + r["completion_tokens"] for r in R.values()]))
secs = lambda R: float(np.mean([r["seconds"] for r in R.values()]))
lo = [i for i in ids if V[i]["decisive_frac"] < 0.5]; hi = [i for i in ids if V[i]["decisive_frac"] >= 0.5]

out = dict(
    n=len(ids), gold=dict(collections.Counter(gold)), baseline_failed_ids=errA,
    A=system(predA), D=system(predD), E=system(predE, True),
    paired=dict(diff=float(okD.mean() - okA.mean()), diff_ci=[float(x) for x in np.percentile(d, [2.5, 97.5])],
                vmad_only_right=b, baseline_only_right=c, both_right=int(((okA == 1) & (okD == 1)).sum()),
                both_wrong=int(((okA == 0) & (okD == 0)).sum()), mcnemar_exact_p=p_mc),
    aurc={k: v[1] for k, v in curves.items()},
    curves={k: v[0] for k, v in curves.items()},
    star=dict(coverage=system(predE, True)["coverage"], risk=1 - (system(predE, True)["selective_acc"] or 0)),
    cost=dict(A_tokens=toks(A), V_tokens=toks(V), A_seconds=secs(A), V_seconds=secs(V),
              A_calls=float(np.mean([r["llm_calls"] for r in A.values()])),
              V_calls=float(np.mean([r["llm_calls"] for r in V.values()]))),
    evidence=dict(snippets=float(np.mean([V[i]["n_evidence"] for i in ids])),
                  domains=float(np.mean([V[i]["n_domains"] for i in ids])),
                  blocked_total=int(sum(V[i]["n_blocked"] for i in ids)),
                  claims_with_blocked=int(sum(V[i]["n_blocked"] > 0 for i in ids)),
                  search_errors=int(sum(V[i]["search_errors"] for i in ids)),
                  unsupported_rate_mean=float(np.mean([V[i]["unsupported_rate"] for i in ids if V[i]["unsupported_rate"] is not None]))),
    thin_evidence=dict(low_n=len(lo), low_fake=sum(V[i]["gold"] == "FAKE" for i in lo),
                       low_acc=float(np.mean([okD[ids.index(i)] for i in lo])) if lo else None,
                       high_n=len(hi), high_acc=float(np.mean([okD[ids.index(i)] for i in hi])) if hi else None),
)
print(json.dumps(out, indent=1))
