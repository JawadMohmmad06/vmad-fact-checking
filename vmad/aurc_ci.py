"""Bootstrap 95% CIs for AURC (and paired AURC differences) and ROC-AUC, full run.
python aurc_ci.py full_run report_full   -> report_full/aurc_ci.json"""
import json, sys
from pathlib import Path
import numpy as np

run, rep = Path(sys.argv[1]), Path(sys.argv[2])
L = lambda p: {json.loads(l)["id"]: json.loads(l) for l in open(p) if l.strip()}
A, V = L(run / "A_full.jsonl"), L(run / "V_full.jsonl")
ids = sorted(V); n = len(ids)
gold = np.array([V[i]["gold"] for i in ids])
okA = np.array([i in A and A[i]["verdict"] == V[i]["gold"] for i in ids], float)
okD = np.array([V[i]["forced_verdict"] == V[i]["gold"] for i in ids], float)
def marg(i):
    s = A[i]["scores"] if i in A else {}
    return abs(s.get("Affirmative", 0) - s.get("Negative", 0))
sc = {"A_margin": (okA, np.array([marg(i) for i in ids], float)),
      "D_confidence": (okD, np.array([abs(V[i]["judge"]["p_true"] - 50) for i in ids], float)),
      "D_evidence": (okD, np.array([V[i]["decisive_frac"] + 0.1 * abs(V[i]["judge"]["p_true"] - 50) / 50 for i in ids], float))}
def aurc(ok, s):
    o = np.argsort(-s, kind="stable"); w = np.cumsum(1 - ok[o]); return float(np.mean(w / np.arange(1, len(ok) + 1)))
rng = np.random.default_rng(0); B = 10000
boot = {k: [] for k in sc}
for _ in range(B):
    ix = rng.integers(0, n, n)
    for k, (ok, s) in sc.items(): boot[k].append(aurc(ok[ix], s[ix]))
ci = lambda x: [float(v) for v in np.percentile(x, [2.5, 97.5])]
out = {"aurc": {k: dict(point=aurc(*sc[k]), ci=ci(boot[k])) for k in sc}}
b = {k: np.array(v) for k, v in boot.items()}
out["diff"] = {"evidence_minus_confidence": dict(point=out["aurc"]["D_evidence"]["point"] - out["aurc"]["D_confidence"]["point"], ci=ci(b["D_evidence"] - b["D_confidence"])),
               "baseline_minus_confidence": dict(point=out["aurc"]["A_margin"]["point"] - out["aurc"]["D_confidence"]["point"], ci=ci(b["A_margin"] - b["D_confidence"]))}
# ROC-AUC for detecting REAL (positive) from each system's score
def auc(y, s):
    pos, neg = s[y == 1], s[y == 0]
    return float(((pos[:, None] > neg[None, :]).sum() + 0.5 * (pos[:, None] == neg[None, :]).sum()) / (len(pos) * len(neg)))
y = (gold == "REAL").astype(int)
pA = np.array([(A[i]["scores"].get("Affirmative", 0) - A[i]["scores"].get("Negative", 0)) if i in A else 0 for i in ids], float)
pV = np.array([V[i]["judge"]["p_true"] for i in ids], float)
out["roc_auc"] = {"A_score_diff": auc(y, pA), "V_p_true": auc(y, pV)}
aucb = {"A": [], "V": []}
for _ in range(2000):
    ix = rng.integers(0, n, n); aucb["A"].append(auc(y[ix], pA[ix])); aucb["V"].append(auc(y[ix], pV[ix]))
out["roc_auc_ci"] = {"A_score_diff": ci(aucb["A"]), "V_p_true": ci(aucb["V"])}
json.dump(out, open(rep / "aurc_ci.json", "w"), indent=1); print(json.dumps(out, indent=1))
