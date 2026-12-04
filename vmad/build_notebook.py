"""Build and execute vmad_results.ipynb (saved outputs) at the repository root.

python vmad/build_notebook.py      (needs nbformat, nbclient, ipykernel, numpy, pandas, matplotlib)
"""
from pathlib import Path
import nbformat as nbf
from nbclient import NotebookClient

ROOT = Path(__file__).resolve().parents[1]
md, code = nbf.v4.new_markdown_cell, nbf.v4.new_code_cell
cells = [
md("""# V-MAD: results notebook

This notebook reproduces **every number, table and figure** in the paper *V-MAD: Evidence-Grounded Multi-Agent Debate with Claim-Level Verification and Abstention for Misinformation Detection* from the raw per-claim outputs of the full 448-claim run.

| Paper item | Notebook section |
|---|---|
| Table I, Section V-A (accuracy, CI, macro-F1, McNemar, paired bootstrap, ROC-AUC, cost) | 4, 6, 9 |
| Confusion counts in Section V-A | 5 |
| Section V-B, Table II, Fig. 2 (abstention, AURC with CIs, risk at 80%/50%) | 7 |
| Section V-C (evidence and verification) | 8 |
| Section V-D (error analysis, example claim) | 8, 10 |
| Fig. 1 (pipeline) | 3 (pipeline definition) |

No model is trained in this work: V-MAD and the baseline prompt a fixed LLM (Qwen2.5-14B-Instruct), so there are no training curves. Running the LLM pipelines needs a GPU (see `README.md`); this notebook only analyses their saved outputs, so it runs on a CPU in under two minutes.

**Open in Colab:** https://colab.research.google.com/github/JawadMohmmad06/vmad-fact-checking/blob/main/vmad_results.ipynb"""),
md("## 1. Setup"),
code("""import os, sys, json, math, platform, collections
from pathlib import Path
if not Path('vmad/full_run/V_full.jsonl').exists():           # e.g. on Colab or Kaggle
    os.system('git clone -q https://github.com/JawadMohmmad06/vmad-fact-checking.git')
    os.chdir('vmad-fact-checking')
import numpy as np, pandas as pd, matplotlib
import matplotlib.pyplot as plt
print('Python', platform.python_version(), '| numpy', np.__version__, '| pandas', pd.__version__, '| matplotlib', matplotlib.__version__)
B = 10_000                                     # bootstrap resamples, as in the paper
rng = np.random.default_rng(0)"""),
md("## 2. Data loading\n\nThe frozen test set and the per-claim outputs of both systems (A = D2D/ED2D implementation baseline, V = V-MAD)."),
code("""test = pd.read_csv('vmad/snopes25_448.csv')
print(test.shape); print(test.gold.value_counts().to_dict())
load = lambda p: {json.loads(l)['id']: json.loads(l) for l in open(p) if l.strip()}
A = load('vmad/full_run/A_full.jsonl')
V = load('vmad/full_run/V_full.jsonl')
A_err = [json.loads(l)['id'] for l in open('vmad/full_run/A_full.errors.jsonl') if l.strip()]
print('baseline outputs:', len(A), '| V-MAD outputs:', len(V), '| baseline failed claims:', A_err)
test.head()"""),
md("""## 3. Preprocessing and model definition

**Preprocessing.** `vmad/make_testset.py` keeps the Snopes25 rows rated *True* (→ REAL) or *False* (→ FAKE), after stripping whitespace from the rating: 196 + 252 = 448 claims. Only the claim sentence is given to the systems; the Snopes article body is dropped. The baseline's one failed claim (context overflow) is counted as wrong with score margin 0.

**Model definition.** Both systems use Qwen2.5-14B-Instruct (bfloat16, vLLM, 32K context, one NVIDIA A40 48 GB). V-MAD (`vmad/vmad_pipeline.py`) makes 5 LLM calls per claim: decompose → retrieve (no LLM) → TRUE and FALSE debaters → verifier → judge. Forced verdict D: REAL if p_true ≥ 50. Abstaining verdict E: the judge's REAL / FAKE / INSUFFICIENT."""),
code("""ids = sorted(V)
assert ids == sorted(test.id) and set(A) | set(A_err) == set(ids)
gold = np.array([V[i]['gold'] for i in ids])
predA = np.array([A[i]['verdict'] if i in A else 'ERROR' for i in ids])
predD = np.array([V[i]['forced_verdict'] for i in ids])
predE = np.array([V[i]['verdict'] for i in ids])
src = open('vmad/vmad_pipeline.py').read()
print([l.strip() for l in src.splitlines() if l.strip().startswith(('MODEL', 'client ='))][:3])
print('LLM calls per claim (V-MAD):', collections.Counter(V[i]['llm_calls'] for i in ids))
print('temperature settings in pipeline:', sorted(set(l.split('temperature=')[1].split(')')[0].split(',')[0] for l in src.splitlines() if 'temperature=' in l)))"""),
md("## 4. Evaluation metrics (Table I)"),
code("""def prf(g, p):
    out = {}
    for pos in ('REAL', 'FAKE'):
        tp = np.sum((g == pos) & (p == pos)); fp = np.sum((g != pos) & (p == pos)); fn = np.sum((g == pos) & (p != pos))
        P = tp / (tp + fp) if tp + fp else 0; R = tp / (tp + fn) if tp + fn else 0
        out[pos] = 2 * P * R / (P + R) if P + R else 0
    return out
def boot_ci(ok):
    s = [ok[rng.integers(0, len(ok), len(ok))].mean() for _ in range(B)]
    return np.percentile(s, [2.5, 97.5])
okA = (predA == gold).astype(float); okD = (predD == gold).astype(float)
# same order of random draws as vmad/full_stats.py, so the intervals match the paper exactly
d = [okD[ix].mean() - okA[ix].mean() for ix in (rng.integers(0, len(ids), len(ids)) for _ in range(B))]
cis = {k: boot_ci((p == gold).astype(float)) for k, p in [('A', predA), ('D', predD), ('E', predE)]}
rows = []
for (name, p), key in zip([('D2D/ED2D impl. (A)', predA), ('V-MAD forced (D)', predD)], 'AD'):
    ok = (p == gold).astype(float); f = prf(gold, p); lo, hi = cis[key]
    rows.append(dict(system=name, coverage='100%', acc=f'{ok.mean():.1%}', ci=f'[{lo:.1%}, {hi:.1%}]',
                     F1_real=round(f['REAL'], 3), F1_fake=round(f['FAKE'], 3), macroF1=round((f['REAL'] + f['FAKE']) / 2 * 100, 1),
                     confident_errors=int(np.sum((p != gold) & np.isin(p, ['REAL', 'FAKE'])))))
ans = np.isin(predE, ['REAL', 'FAKE'])
rows.append(dict(system='V-MAD abstain (E)', coverage=f'{ans.mean():.1%}', acc=f'{(predE[ans] == gold[ans]).mean():.1%} on answered',
                 ci='', F1_real='', F1_fake='', macroF1='', confident_errors=int(np.sum(predE[ans] != gold[ans]))))
pd.DataFrame(rows)"""),
code("""b = int(np.sum((okD == 1) & (okA == 0))); c = int(np.sum((okA == 1) & (okD == 0)))
p_mc = min(1.0, 2 * sum(math.comb(b + c, k) for k in range(min(b, c) + 1)) / 2 ** (b + c))
print(f'V-MAD only right: {b}, baseline only right: {c}, both right: {int(np.sum(okA * okD))}, both wrong: {int(np.sum((1 - okA) * (1 - okD)))}')
print(f'exact McNemar p = {p_mc:.2e}')
print(f'accuracy difference = {okD.mean() - okA.mean():+.1%}, paired bootstrap 95% CI [{np.percentile(d, 2.5):+.1%}, {np.percentile(d, 97.5):+.1%}]')"""),
md("## 5. Confusion matrices"),
code("""fig, axes = plt.subplots(1, 3, figsize=(12, 3.4))
for ax, (name, p, cols) in zip(axes, [('D2D/ED2D impl. (A)', predA, ['REAL', 'FAKE', 'ERROR']),
                                      ('V-MAD forced (D)', predD, ['REAL', 'FAKE']),
                                      ('V-MAD abstain (E)', predE, ['REAL', 'FAKE', 'INSUFFICIENT'])]):
    M = np.array([[np.sum((gold == g) & (p == q)) for q in cols] for g in ['REAL', 'FAKE']])
    ax.imshow(M, cmap='Blues')
    for r in range(2):
        for k in range(len(cols)):
            ax.text(k, r, M[r, k], ha='center', va='center', color='white' if M[r, k] > M.max() / 2 else 'black')
    ax.set_xticks(range(len(cols)), cols); ax.set_yticks([0, 1], ['REAL', 'FAKE'])
    ax.set_xlabel('predicted'); ax.set_ylabel('gold'); ax.set_title(name)
plt.tight_layout(); plt.show()"""),
md("## 6. ROC curves\n\nScores: V-MAD's p_true, and the baseline's judge-score difference (Affirmative − Negative). Positive class = REAL."),
code("""y = (gold == 'REAL').astype(int)
sA = np.array([(A[i]['scores'].get('Affirmative', 0) - A[i]['scores'].get('Negative', 0)) if i in A else 0 for i in ids], float)
sV = np.array([V[i]['judge']['p_true'] for i in ids], float)
def auc(y, s):
    pos, neg = s[y == 1], s[y == 0]
    return ((pos[:, None] > neg[None, :]).sum() + 0.5 * (pos[:, None] == neg[None, :]).sum()) / (len(pos) * len(neg))
def roc(y, s):
    th = np.r_[np.inf, np.unique(s)[::-1]]
    return [np.mean(s[y == 0] >= t) for t in th], [np.mean(s[y == 1] >= t) for t in th]
for name, s in [('baseline score diff', sA), ('V-MAD p_true', sV)]:
    print(f'{name}: ROC-AUC = {auc(y, s):.3f}   (95% CI in section 7)')
plt.figure(figsize=(4.2, 4))
for name, s, col in [('D2D/ED2D impl.', sA, '#8A93A3'), ('V-MAD', sV, '#0F8A8A')]:
    fpr, tpr = roc(y, s); plt.plot(fpr, tpr, label=f'{name} (AUC {auc(y, s):.3f})', color=col)
plt.plot([0, 1], [0, 1], ':', color='k', lw=0.8); plt.xlabel('false positive rate'); plt.ylabel('true positive rate')
plt.legend(loc='lower right'); plt.title('ROC, positive class = REAL'); plt.show()"""),
md("## 7. Abstention and risk–coverage (Section V-B, Table II, Fig. 2)"),
code("""ab = ~ans
print(f'abstained: {ab.sum()} ({collections.Counter(gold[ab])}), answered {ans.sum()}, right {np.sum(predE[ans] == gold[ans])}')
print(f'forced verdict right on {np.sum(predD[ab] == gold[ab])} of the abstained claims, wrong on {np.sum(predD[ab] != gold[ab])}')
margin = np.array([abs(A[i]['scores'].get('Affirmative', 0) - A[i]['scores'].get('Negative', 0)) if i in A else 0 for i in ids], float)
conf = np.abs(sV - 50)
evid = np.array([V[i]['decisive_frac'] for i in ids]) + 0.1 * conf / 50
scores = {'D2D/ED2D, margin': (okA, margin), 'V-MAD, confidence': (okD, conf), 'V-MAD, evidence cov.': (okD, evid)}
def curve(ok, s):
    o = np.argsort(-s, kind='stable'); w = np.cumsum(1 - ok[o]); n = len(ok)
    return np.arange(1, n + 1) / n, w / np.arange(1, n + 1)
def aurc(ok, s): return curve(ok, s)[1].mean()
boots = {k: [] for k in scores}
r3 = np.random.default_rng(0)
for _ in range(B):
    ix = r3.integers(0, len(ids), len(ids))
    for k, (ok, s) in scores.items(): boots[k].append(aurc(ok[ix], s[ix]))
rows = []
for k, (ok, s) in scores.items():
    cov, risk = curve(ok, s); lo, hi = np.percentile(boots[k], [2.5, 97.5])
    rows.append(dict(score=k, AURC=round(aurc(ok, s), 3), CI=f'[{lo:.3f}, {hi:.3f}]',
                     risk_at_80=f'{risk[round(.8 * len(ids)) - 1]:.1%}', risk_at_50=f'{risk[round(.5 * len(ids)) - 1]:.1%}'))
aucb = {'A': [], 'V': []}
for _ in range(2000):   # ROC-AUC intervals, continuing the same random stream as vmad/aurc_ci.py
    ix = r3.integers(0, len(ids), len(ids)); aucb['A'].append(auc(y[ix], sA[ix])); aucb['V'].append(auc(y[ix], sV[ix]))
for k, s in [('A', sA), ('V', sV)]:
    print(f"ROC-AUC {'baseline' if k == 'A' else 'V-MAD'}: {auc(y, s):.3f} [{np.percentile(aucb[k], 2.5):.3f}, {np.percentile(aucb[k], 97.5):.3f}]")
dd = np.array(boots['V-MAD, evidence cov.']) - np.array(boots['V-MAD, confidence'])
print(f'AURC(evidence) - AURC(confidence) = {aurc(*scores["V-MAD, evidence cov."]) - aurc(*scores["V-MAD, confidence"]):+.3f} [{np.percentile(dd, 2.5):+.3f}, {np.percentile(dd, 97.5):+.3f}]')
pd.DataFrame(rows)"""),
code("""plt.figure(figsize=(5.2, 3.6))
for (k, (ok, s)), col, ls in zip(scores.items(), ['#8A93A3', '#0F8A8A', '#E8A33B'], ['-', '--', ':']):
    cov, risk = curve(ok, s); plt.plot(cov, risk, ls, color=col, label=k)
plt.plot(ans.mean(), np.mean(predE[ans] != gold[ans]), '*', ms=14, color='#E8A33B', mec='#16213D', label='V-MAD abstains')
plt.ylim(0, 0.5); plt.xlim(0, 1); plt.xlabel('coverage'); plt.ylabel('risk (error on answered)'); plt.legend(fontsize=8)
plt.title('Risk-coverage (paper Fig. 2)'); plt.show()"""),
md("## 8. Evidence, verification and error analysis (Sections V-C, V-D)"),
code("""ev = [e for i in ids for e in V[i]['evidence']]
print('snippets:', len(ev), collections.Counter(e.get('source') for e in ev), f'| per claim {len(ev) / len(ids):.1f}, domains {np.mean([V[i]["n_domains"] for i in ids]):.1f}')
print('blocked fact-check results:', sum(V[i]['n_blocked'] for i in ids), 'in', sum(V[i]['n_blocked'] > 0 for i in ids), 'claims; search errors:', sum(V[i]['search_errors'] for i in ids))
facts = [f['label'] for i in ids for f in V[i]['facts']]
print('facts:', len(facts), collections.Counter(facts), f'| per claim {len(facts) / len(ids):.1f}, mean decisive fraction {np.mean([V[i]["decisive_frac"] for i in ids]):.3f}')
asr = [a['label'] for i in ids for a in V[i]['assertions']]
c = collections.Counter(asr); print('assertions:', len(asr), c, f'| unsupported pooled {1 - c["SUPPORTED"] / len(asr):.1%}')
ur = {i: V[i]['unsupported_rate'] for i in ids if V[i]['unsupported_rate'] is not None}
print(f'unsupported per claim {np.mean(list(ur.values())):.1%}; wrong {np.mean([ur[i] for i in ur if V[i]["forced_verdict"] != V[i]["gold"]]):.1%} vs right {np.mean([ur[i] for i in ur if V[i]["forced_verdict"] == V[i]["gold"]]):.1%}')
lo = np.array([V[i]['decisive_frac'] < 0.5 for i in ids])
print(f'thin evidence (decisive < 0.5): {lo.sum()} claims, {np.sum(gold[lo] == "FAKE")} FAKE; accuracy {okD[lo].mean():.1%} ({int(okD[lo].sum())} right) vs {okD[~lo].mean():.1%} on the other {(~lo).sum()}')
print(f'  FAKE right {int(okD[lo & (gold == "FAKE")].sum())}/{np.sum(lo & (gold == "FAKE"))}, REAL right {int(okD[lo & (gold == "REAL")].sum())}/{np.sum(lo & (gold == "REAL"))}; errors here {int((1 - okD[lo]).sum())} of {int((1 - okD).sum())}')"""),
md("## 9. Cost per claim"),
code("""for name, R in [('baseline', A), ('V-MAD', V)]:
    pt = np.mean([r['prompt_tokens'] for r in R.values()]); ct = np.mean([r['completion_tokens'] for r in R.values()])
    print(f'{name}: {pt + ct:,.0f} tokens ({pt:,.0f} prompt + {ct:,.0f} completion), {np.mean([r["llm_calls"] for r in R.values()]):.1f} calls, {np.mean([r["seconds"] for r in R.values()]):.0f} s')"""),
md("""## 10. Explainability output

V-MAD's decision is explained by its intermediate outputs: the atomic facts with verifier labels and evidence ids, the cited evidence, the debaters' assertions with verifier labels, and the judge's rationale. Below is the paper's example claim (Section V-D) and one abstained claim."""),
code("""def explain(i):
    r = V[i]
    print(f"[{i}] gold={r['gold']} | V-MAD verdict={r['verdict']} (forced {r['forced_verdict']}, p_true={r['judge']['p_true']}) | baseline={A[i]['verdict'] if i in A else 'ERROR'} {A[i]['scores'] if i in A else ''}")
    print('CLAIM:', r['claim'][:300])
    print('ATOMIC FACTS:')
    for f in r['facts']: print(f"  - {f['label']:<13} {f['evidence']}  {f['fact'][:120]}")
    print('EVIDENCE (first 4):')
    for k, e in enumerate(r['evidence'][:4], 1): print(f"  E{k} [{e.get('source')}] {e.get('domain', '')}: {e.get('title', '')[:90]}")
    print('DEBATER ASSERTIONS:')
    for a in r['assertions']: print(f"  - {a['side']:<5} {a['label']:<13} {a['assertion'][:110]}")
    print('JUDGE RATIONALE:', r['judge']['rationale'][:400]); print()
explain('snopes25-0793')
explain('snopes25-0003')"""),
md("## 11. Summary\n\nAll numbers above match the paper (Tables I–II, Fig. 2 and Sections V-A to V-D). The same values are also written to `vmad/report_full/stats.json`, `extras.json` and `aurc_ci.json` by the scripts `full_stats.py`, `full_extras.py` and `aurc_ci.py`."),
]
nb = nbf.v4.new_notebook(cells=cells, metadata={"kernelspec": {"name": "python3", "display_name": "Python 3", "language": "python"}})
NotebookClient(nb, timeout=900, kernel_name="python3", resources={"metadata": {"path": str(ROOT)}}).execute()
nbf.write(nb, ROOT / "vmad_results.ipynb")
print("wrote", ROOT / "vmad_results.ipynb")
