"""Extra numbers + paper figure for the full run (local, needs matplotlib).
python full_extras.py full_run report_full ../paper/fig_risk_coverage.pdf"""
import json, sys, collections
from pathlib import Path
import matplotlib; matplotlib.use("Agg"); import matplotlib.pyplot as plt
run, rep, figpath = Path(sys.argv[1]), Path(sys.argv[2]), sys.argv[3]
L = lambda p: {json.loads(l)["id"]: json.loads(l) for l in open(p) if l.strip()}
A, V = L(run/"A_full.jsonl"), L(run/"V_full.jsonl"); S = json.load(open(rep/"stats.json"))
ids = sorted(V); C = collections.Counter
out = {}
out["A_conf"] = {"->".join(k): v for k, v in C((A[i]["gold"], A[i]["verdict"]) if i in A else (V[i]["gold"], "ERROR") for i in ids).items()}
out["D_conf"] = {"->".join(k): v for k, v in C((V[i]["gold"], V[i]["forced_verdict"]) for i in ids).items()}
ab = [i for i in ids if V[i]["verdict"] not in ("REAL", "FAKE")]
out["abstain_by_gold"] = dict(C(V[i]["gold"] for i in ab))
out["abstain_forced_right"] = sum(V[i]["forced_verdict"] == V[i]["gold"] for i in ab)
out["abstain_n"] = len(ab)
out["E_answered_right"] = sum(V[i]["verdict"] == V[i]["gold"] for i in ids if i not in ab)
def at(curve, c):
    pts = S["curves"][curve]; k = max(1, round(c * len(pts))); return pts[k-1][1]
out["risk"] = {k: {"80": at(k, .8), "50": at(k, .5)} for k in S["curves"]}
ev = [e for i in ids for e in V[i]["evidence"]]
out["snippets"] = dict(total=len(ev), **C(e["source"] for e in ev))
facts = [f for i in ids for f in V[i]["facts"]]
out["facts"] = dict(total=len(facts), per_claim=len(facts)/len(ids), **C(f["label"] for f in facts))
out["decisive_mean"] = sum(V[i]["decisive_frac"] for i in ids)/len(ids)
asr = [a for i in ids for a in V[i]["assertions"]]
out["assertions"] = dict(total=len(asr), **C(a["label"] for a in asr))
ur = [V[i]["unsupported_rate"] for i in ids if V[i]["unsupported_rate"] is not None]
out["unsupported_pooled"] = 1 - out["assertions"].get("SUPPORTED", 0)/len(asr); out["unsupported_mean"] = sum(ur)/len(ur)
okD = {i: V[i]["forced_verdict"] == V[i]["gold"] for i in ids}
lo = [i for i in ids if V[i]["decisive_frac"] < .5]
out["low"] = dict(n=len(lo), fake=sum(V[i]["gold"]=="FAKE" for i in lo), right=sum(okD[i] for i in lo),
                  fake_right=sum(okD[i] for i in lo if V[i]["gold"]=="FAKE"), real=sum(V[i]["gold"]=="REAL" for i in lo),
                  real_right=sum(okD[i] for i in lo if V[i]["gold"]=="REAL"))
out["errors_in_low"] = sum(not okD[i] for i in lo); out["errors_total"] = sum(not okD[i] for i in ids)
# unsupported rate in correct vs wrong forced verdicts
for k, sel in (("ur_right", [i for i in ids if okD[i]]), ("ur_wrong", [i for i in ids if not okD[i]])):
    v = [V[i]["unsupported_rate"] for i in sel if V[i]["unsupported_rate"] is not None]; out[k] = sum(v)/len(v)
tok = lambda R, k: sum(r[k] for r in R.values())/len(R)
out["tokens"] = dict(A_prompt=tok(A,"prompt_tokens"), A_comp=tok(A,"completion_tokens"), V_prompt=tok(V,"prompt_tokens"), V_comp=tok(V,"completion_tokens"))
print(json.dumps(out, indent=1, default=str))
json.dump(out, open(rep/"extras.json", "w"), indent=1, default=str)
fig, ax = plt.subplots(figsize=(6, 4.2), dpi=160)
names = {"A_margin": ("D2D/ED2D impl., score margin", "-", "#888888"),
         "D_confidence": ("V-MAD, plain confidence", "--", "#2a7fbf"),
         "D_evidence": ("V-MAD, evidence coverage", "-", "#d1495b")}
for k, (lab, ls, col) in names.items():
    cov, risk = zip(*S["curves"][k]); ax.plot(cov, risk, ls, color=col, lw=2, label=f"{lab} (AURC {S['aurc'][k]:.3f})")
st = S["star"]; ax.scatter([st["coverage"]], [st["risk"]], color="#d1495b", marker="*", s=180, zorder=5,
                            label=f"V-MAD judge abstains (cov {st['coverage']:.0%}, risk {st['risk']:.1%})")
ax.set_xlabel("Coverage (share of claims answered)"); ax.set_ylabel("Risk (error rate on answered claims)")
ax.set_title(f"Risk vs coverage, Snopes25 (n={len(ids)})"); ax.set_xlim(0, 1.02); ax.set_ylim(0, 0.6)
ax.grid(alpha=.3); ax.legend(fontsize=7, loc="upper left"); fig.tight_layout()
fig.savefig(figpath); fig.savefig(rep/"risk_coverage_448.png")
