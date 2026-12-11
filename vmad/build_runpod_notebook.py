"""Write vmad_runpod_run.ipynb: a notebook that RUNS V-MAD and multimodal V-MAD on a GPU.

Unlike vmad_results.ipynb (analysis of saved outputs, CPU only), this notebook starts the
LLM servers itself and runs the pipelines live, so the saved outputs show every step.
Execute it on a GPU pod (A40 48 GB was used), from the repository root:
    python vmad/build_runpod_notebook.py
    papermill vmad_runpod_run.ipynb vmad_runpod_run.ipynb --log-output
"""
from pathlib import Path
import nbformat as nbf

ROOT = Path(__file__).resolve().parents[1]
md, code = nbf.v4.new_markdown_cell, nbf.v4.new_code_cell

cells = [
md("""# V-MAD and multimodal V-MAD: live run on a GPU (RunPod)

This notebook **runs** the two systems end to end and keeps every output, so you can see what each step does:

* **Part A: V-MAD (text).** All 448 Snopes25 claims, with live web and Wikipedia search: decompose → retrieve → debate → verify → decide (the judge may abstain).
* **Part B: Multimodal V-MAD (extra).** The 61 claims that are about a photo. A vision model (Qwen2.5-VL-7B) describes the image, and V-MAD is run again with and without that description. The evidence is the same in both arms, so the image is the only difference.

The results are compared with the archived run that the paper reports (`vmad/full_run/`, searched on 3 Dec 2026). Web search results change over time, so this new run will differ a little from the paper.

**Setup.** One NVIDIA A40 (48 GB) on RunPod. vLLM serves Qwen2.5-14B-Instruct (port 8000) and, for Part B, Qwen2.5-VL-7B-Instruct (port 8010). Both use temperature 0 and seed 0 except the debaters (0.3). For the analysis-only notebook (CPU, paper numbers) see `vmad_results.ipynb`.

*Claim images are third-party (Snopes page images), so they are downloaded at run time and are not shown or stored in this notebook.*"""),

md("## 1. Environment"),
code("""import os, sys, json, time, signal, subprocess, collections, datetime, platform
from pathlib import Path
os.environ.setdefault('HF_HOME', '/workspace/hf')
ROOT = Path.cwd(); assert (ROOT / 'vmad/vmad_pipeline.py').exists(), 'run from the repository root'
OUT = ROOT / 'vmad/notebook_run'; OUT.mkdir(exist_ok=True)
print('started', datetime.datetime.now(datetime.timezone.utc).strftime('%Y-%m-%d %H:%M UTC'))
print('python', platform.python_version())
print(subprocess.run(['nvidia-smi', '--query-gpu=name,memory.total,driver_version', '--format=csv'],
                     capture_output=True, text=True).stdout)"""),
code("""import importlib.metadata as md_
for p in ['vllm', 'torch', 'openai', 'ddgs', 'pandas', 'numpy', 'matplotlib']:
    print(f'{p:12s}', md_.version(p))"""),
code("""import numpy as np, pandas as pd, matplotlib.pyplot as plt, requests

def start_server(model, name, port, extra=''):
    \"\"\"Start a vLLM OpenAI-compatible server in the background and wait until it answers.\"\"\"
    log = OUT / f'vllm_{name}.log'
    cmd = (f'vllm serve {model} --served-model-name {name} --port {port} '
           f'--gpu-memory-utilization 0.92 --max-model-len 32768 {extra}')
    p = subprocess.Popen(cmd, shell=True, stdout=open(log, 'w'), stderr=subprocess.STDOUT,
                         start_new_session=True)
    t0 = time.time()
    while True:
        try:
            if requests.get(f'http://localhost:{port}/v1/models', timeout=5).ok: break
        except Exception: pass
        if p.poll() is not None: raise RuntimeError(open(log).read()[-3000:])
        time.sleep(10)
    print(f'{name} ready on :{port} after {time.time()-t0:.0f}s  ({model})')
    return p

def stop_server(p):
    os.killpg(os.getpgid(p.pid), signal.SIGTERM)
    try: p.wait(120)
    except subprocess.TimeoutExpired: os.killpg(os.getpgid(p.pid), signal.SIGKILL)
    time.sleep(15)   # let the GPU memory free
    print('server stopped; GPU memory used now:',
          subprocess.run(['nvidia-smi', '--query-gpu=memory.used', '--format=csv,noheader'],
                         capture_output=True, text=True).stdout.strip())"""),

md("## 2. Start the text LLM (Qwen2.5-14B-Instruct)"),
code("""llm_server = start_server('Qwen/Qwen2.5-14B-Instruct', 'qwen14b', 8000)
sys.path.insert(0, str(ROOT / 'vmad')); sys.path.insert(0, str(ROOT / 'vmad/multimodal'))
import vmad_pipeline as vp
print(vp.client.chat.completions.create(model='qwen14b', max_tokens=20, temperature=0,
      messages=[{'role': 'user', 'content': 'Say hello in five words.'}]).choices[0].message.content)"""),

md("""# Part A: V-MAD on all 448 claims

## 3. Test set
448 Snopes fact-checks published after the model's training data (June–Nov 2025), labelled REAL (True/Mostly True/Correct Attribution) or FAKE (False/Mostly False/Fake/Miscaptioned/…)."""),
code("""test = pd.read_csv('vmad/snopes25_448.csv', dtype=str)
print(test.shape, test.gold.value_counts().to_dict())
test[['id', 'date', 'gold', 'claim']].head(8)"""),

md("""## 4. One claim, step by step
The same five LLM calls that run for every claim, printed one by one. The leakage guard drops Snopes and other fact-check sites from the search results, so the system cannot copy the answer."""),
code("""row = test.set_index('id').loc['snopes25-0003']; claim = row.claim
for k in ('calls', 'prompt', 'completion', 'search_errors', 'blocked'): setattr(vp._usage, k, 0)
print('CLAIM:', claim, '| gold:', row.gold)
facts, queries = vp.decompose(claim)
print('\\n1) DECOMPOSE\\n facts:', *facts, sep='\\n  - '); print(' queries:', queries)
ev = vp.retrieve(queries); ev_txt = vp.fmt_evidence(ev)
print(f'\\n2) RETRIEVE  {len(ev)} snippets kept, {vp._usage.blocked} fact-check results blocked')
for e in ev: print(f"  [{e['id']}] {e['domain']:28s} {e['title'][:70]}")
turns = vp.debate(claim, ev_txt)
print('\\n3) DEBATE\\n TRUE side:', turns['TRUE'], '\\n\\n FALSE side:', turns['FALSE'])
fl, al = vp.verify(claim, facts, ev_txt, turns)
print('\\n4) VERIFY')
for f in fl: print(f"  fact      {f['label']:13s} {f['evidence']} {f['fact']}")
for a in al: print(f"  [{a['side']:5s}]   {a['label']:13s} {a['evidence']} {a['assertion'][:90]}")
j = vp.decide(claim, ev_txt, fl, al, turns)
print('\\n5) DECIDE', json.dumps(j, indent=1))
print(f'\\n{vp._usage.calls} LLM calls, {vp._usage.prompt + vp._usage.completion} tokens')"""),

md("""## 5. Run all 448 claims
16 claims in parallel; web search is serialised (one query per second) to stay polite. One line per finished claim: verdict, p(true), gold label, number of evidence snippets, share of facts the evidence settles. The output file is resumable."""),
code("""from concurrent.futures import ThreadPoolExecutor, as_completed
V_OUT = OUT / 'V_notebook.jsonl'
done = {json.loads(l)['id'] for l in open(V_OUT)} if V_OUT.exists() else set()
todo = [r for r in test.to_dict('records') if r['id'] not in done]
print(len(test), 'claims,', len(done), 'already done,', len(todo), 'to run'); t0 = time.time()
with ThreadPoolExecutor(16) as ex, open(V_OUT, 'a') as fh:
    futs = {ex.submit(vp.run_one, r): r for r in todo}
    for n, f in enumerate(as_completed(futs), 1):
        r = futs[f]
        try:
            rec = f.result(); fh.write(json.dumps(rec, ensure_ascii=False) + '\\n'); fh.flush()
            ok = '✓' if rec['forced_verdict'] == rec['gold'] else '✗'
            print(f"[{n:3d}/{len(todo)}] {r['id']} {rec['verdict']:12s} p={rec['judge']['p_true']:3.0f} "
                  f"gold={rec['gold']} {ok} ev={rec['n_evidence']:2d} dec={rec['decisive_frac']:.2f} "
                  f"| {(time.time()-t0)/60:5.1f} min", flush=True)
        except Exception as e:
            print(f"[{n:3d}/{len(todo)}] {r['id']} ERROR {e!r}"[:150], flush=True)
print(f'finished in {(time.time()-t0)/60:.1f} min')"""),

md("## 6. Results: this run vs the paper's run and the D2D/ED2D baseline"),
code("""L = lambda p: {json.loads(l)['id']: json.loads(l) for l in open(p) if l.strip()}
N = L(V_OUT); P = L('vmad/full_run/V_full.jsonl'); A = L('vmad/full_run/A_full.jsonl')
ids = sorted(set(N) & set(P)); print(len(ids), 'claims scored')
gold = np.array([P[i]['gold'] for i in ids])

def summary(pred_forced, verdict, toks, calls):
    pf, v = np.array(pred_forced), np.array(verdict); ok = pf == gold
    f1 = []
    for c in ('REAL', 'FAKE'):
        tp = np.sum((gold == c) & (pf == c)); pr = tp / max(1, np.sum(pf == c)); rc = tp / max(1, np.sum(gold == c))
        f1.append(2 * pr * rc / max(1e-9, pr + rc))
    ans = v != 'INSUFFICIENT'
    return {'accuracy %': 100 * ok.mean(), 'macro-F1': np.mean(f1),
            'REAL right': f"{np.sum(ok & (gold=='REAL'))}/{np.sum(gold=='REAL')}",
            'FAKE right': f"{np.sum(ok & (gold=='FAKE'))}/{np.sum(gold=='FAKE')}",
            'coverage %': 100 * ans.mean(),
            'acc. answered %': 100 * np.mean(v[ans] == gold[ans]) if ans.any() else np.nan,
            'confident errors': int(np.sum(ans & (v != gold))),
            'LLM calls/claim': np.mean(calls), 'tokens/claim': np.mean(toks)}

tok = lambda R: [R[i]['prompt_tokens'] + R[i]['completion_tokens'] for i in ids if i in R]
a_v = [A[i]['verdict'] if i in A else 'INSUFFICIENT' for i in ids]
tab = pd.DataFrame({
  'D2D/ED2D baseline (paper run)': summary([x if x != 'INSUFFICIENT' else 'X' for x in a_v], a_v, tok(A), [A[i]['llm_calls'] for i in ids if i in A]),
  'V-MAD (paper run, 3 Dec)': summary([P[i]['forced_verdict'] for i in ids], [P[i]['verdict'] for i in ids], tok(P), [P[i]['llm_calls'] for i in ids]),
  'V-MAD (this notebook run)': summary([N[i]['forced_verdict'] for i in ids], [N[i]['verdict'] for i in ids], tok(N), [N[i]['llm_calls'] for i in ids]),
}).T
tab.round(3)"""),
code("""okN = np.array([N[i]['forced_verdict'] == P[i]['gold'] for i in ids]); okP = np.array([P[i]['forced_verdict'] == P[i]['gold'] for i in ids])
okA = np.array([i in A and A[i]['verdict'] == P[i]['gold'] for i in ids])
def mcnemar(x, y):
    b, c = int(np.sum(x & ~y)), int(np.sum(~x & y)); n, k = b + c, min(b, c)
    from math import comb
    return b, c, min(1.0, 2 * sum(comb(n, j) for j in range(k + 1)) / 2 ** n) if n else 1.0
b, c, p = mcnemar(okN, okA); print(f'this run vs baseline: V-MAD only right {b}, baseline only right {c}, exact McNemar p = {p:.2e}')
b, c, p = mcnemar(okN, okP); print(f'this run vs paper run: only new right {b}, only old right {c}, p = {p:.3f}')
print(f"same forced verdict as the paper run on {np.mean([N[i]['forced_verdict']==P[i]['forced_verdict'] for i in ids]):.1%} of claims")
rng = np.random.default_rng(0); bs = [okN[rng.integers(0, len(ids), len(ids))].mean() for _ in range(5000)]
print(f'this run accuracy {okN.mean():.1%}, 95% bootstrap CI [{np.percentile(bs, 2.5):.1%}, {np.percentile(bs, 97.5):.1%}]')"""),

md("""## 7. Abstention and risk–coverage
V-MAD may answer INSUFFICIENT. Sorting claims by confidence |p(true) − 50| and answering only the most confident ones traces the risk–coverage curve (lower area = better)."""),
code("""def rc(ok, s):
    o = np.argsort(-s, kind='stable'); err = np.cumsum(1 - ok[o]); n = np.arange(1, len(ok) + 1)
    return n / len(ok), err / n
conf = lambda R: np.array([abs(R[i]['judge']['p_true'] - 50) for i in ids], float)
margin = np.array([abs(A[i]['scores'].get('Affirmative', 0) - A[i]['scores'].get('Negative', 0)) if i in A else 0 for i in ids], float)
plt.figure(figsize=(5.6, 3.8))
for (lab, ok, s, col, ls) in [('D2D/ED2D baseline', okA.astype(float), margin, '#8A93A3', '--'),
                              ('V-MAD (paper run)', okP.astype(float), conf(P), '#E8A33B', ':'),
                              ('V-MAD (this run)', okN.astype(float), conf(N), '#0F8A8A', '-')]:
    cv, rk = rc(ok, s); plt.plot(cv, rk, ls, color=col, lw=2, label=f'{lab}  AURC={rk.mean():.3f}')
plt.xlabel('coverage (share of claims answered)'); plt.ylabel('risk (error rate on answered)')
plt.legend(frameon=False); plt.grid(alpha=.3); plt.title('Risk–coverage, 448 claims'); plt.tight_layout(); plt.show()
v = np.array([N[i]['verdict'] for i in ids])
print('this run verdicts:', collections.Counter(v))
print('abstained on', collections.Counter(gold[v == 'INSUFFICIENT']))"""),

md("## 8. Evidence and verification statistics"),
code("""ev = [e for i in ids for e in N[i]['evidence']]
print(f"snippets/claim {len(ev)/len(ids):.1f} | web {sum(e['source']=='web' for e in ev)}, wikipedia {sum(e['source']=='wikipedia' for e in ev)}")
print('leakage check: snippets from fact-check sites', sum(vp._blocked(e['url']) for e in ev), '| snippets without a domain', sum(not e['domain'] for e in ev))
print(f"domains/claim {np.mean([N[i]['n_domains'] for i in ids]):.1f} | fact-check results blocked {sum(N[i]['n_blocked'] for i in ids)} | search failures {sum(N[i]['search_errors'] for i in ids)}")
fl = collections.Counter(f['label'] for i in ids for f in N[i]['facts'])
print('atomic-fact labels:', dict(fl), f"→ {fl['UNVERIFIABLE']/sum(fl.values()):.0%} unverifiable")
ur = [N[i]['unsupported_rate'] for i in ids if N[i]['unsupported_rate'] is not None]
print(f'debater assertions not supported by evidence: {np.mean(ur):.0%}')
dec = np.array([N[i]['decisive_frac'] for i in ids])
for lo, hi in [(0, .01), (.01, .5), (.5, 1.01)]:
    m = (dec >= lo) & (dec < hi)
    print(f'decisive share in [{lo:.2f},{min(hi,1):.2f}): {m.sum():3d} claims, accuracy {okN[m].mean():.0%}')"""),

md("## 9. Example outputs (explainability)"),
code("""def explain(i):
    r = N[i]; print(f"[{i}] gold={r['gold']} | verdict={r['verdict']} (forced {r['forced_verdict']}, p_true={r['judge']['p_true']:.0f})")
    print('claim:', r['claim'])
    for f in r['facts']: print(f"  {f['label']:13s} {f['evidence']} {f['fact']}")
    print('  judge:', r['judge']['rationale']); print()
right = [i for i in ids if N[i]['verdict'] == N[i]['gold']][:2]
wrong = [i for i in ids if N[i]['verdict'] not in (N[i]['gold'], 'INSUFFICIENT')][:2]
absn = [i for i in ids if N[i]['verdict'] == 'INSUFFICIENT'][:1]
for i in right + wrong + absn: explain(i)"""),

md("""# Part B (extra): multimodal V-MAD on the 61 image claims

## 10. Download the claim images
Claims that mention an image, photo, picture, screenshot or meme (61 claims: 50 REAL, 11 FAKE). The image is the Snopes page's preview image; only the image file is fetched, not the article text."""),
code("""r = subprocess.run([sys.executable, 'vmad/multimodal/get_images.py'], capture_output=True, text=True)
print(r.stdout[-400:], r.stderr[-400:])
claims = [c for c in json.load(open('vmad/multimodal/image_claims.json')) if 'image' in c]
print(len(claims), 'image claims', collections.Counter(c['gold'] for c in claims))"""),

md("## 11. Look: the vision model describes each image\nThe 14B text model is stopped and Qwen2.5-VL-7B is started (one GPU). The VL model is told to describe, not to judge; any mention of fact-check sites is removed."),
code("""stop_server(llm_server)
vl_server = start_server('Qwen/Qwen2.5-VL-7B-Instruct', 'qwen-vl', 8010,
                         '--limit-mm-per-prompt \\'{"image": 1}\\'')
import describe_images as di
D_OUT = OUT / 'image_descriptions_notebook.json'; desc = []; t0 = time.time()
for n, c in enumerate(claims, 1):
    desc.append(di.describe(c))
    print(f"[{n:2d}/{len(claims)}] {c['id']} {c['gold']}: {desc[-1]['text'][:140]}", flush=True)
json.dump(desc, open(D_OUT, 'w'), indent=1, ensure_ascii=False)
print(f'{len(desc)} descriptions in {(time.time()-t0)/60:.1f} min, {np.mean([d["tokens"] for d in desc]):.0f} tokens each')"""),
code("""d0 = desc[0]; print('claim:', claims[0]['claim']); print(json.dumps(d0['description'], indent=1, ensure_ascii=False))"""),

md("## 12. Debate, verify, decide with and without the image\nThe 14B model is started again. Both arms use the facts and evidence retrieved in Part A for that claim; the image arm adds one evidence item `[IMG]` (the description)."),
code("""stop_server(vl_server)
llm_server = start_server('Qwen/Qwen2.5-14B-Instruct', 'qwen14b', 8000)
import vmad_mm
dmap = {d['id']: d['text'] for d in desc}
recs = [N[c['id']] for c in claims if c['id'] in N]
res = {}
for arm in ('text', 'image'):
    t0 = time.time()
    with ThreadPoolExecutor(8) as ex:
        res[arm] = {r['id']: r for r in ex.map(lambda rec: vmad_mm.run(rec, dmap.get(rec['id'], ''), arm), recs)}
    with open(OUT / f'mm_{arm}_notebook.jsonl', 'w') as fh:
        for r in res[arm].values(): fh.write(json.dumps(r, ensure_ascii=False) + '\\n')
    acc = np.mean([r['forced_verdict'] == r['gold'] for r in res[arm].values()])
    print(f'{arm:5s} arm: {len(res[arm])} claims, accuracy {acc:.1%}, {(time.time()-t0)/60:.1f} min')"""),
code("""mids = sorted(res['text']); g = np.array([res['text'][i]['gold'] for i in mids])
def arm_stats(R):
    pf = np.array([R[i]['forced_verdict'] for i in mids]); v = np.array([R[i]['verdict'] for i in mids]); ans = v != 'INSUFFICIENT'
    return {'accuracy %': 100 * np.mean(pf == g), 'REAL right': f"{np.sum((pf==g)&(g=='REAL'))}/{np.sum(g=='REAL')}",
            'FAKE right': f"{np.sum((pf==g)&(g=='FAKE'))}/{np.sum(g=='FAKE')}", 'coverage %': 100 * ans.mean(),
            'acc. answered %': 100 * np.mean(v[ans] == g[ans]), 'confident errors': int(np.sum(ans & (v != g))),
            'tokens/claim': np.mean([R[i]['prompt_tokens'] + R[i]['completion_tokens'] for i in mids])}
mm = pd.DataFrame({'V-MAD run (Part A)': arm_stats(N), 'text only': arm_stats(res['text']), 'with image': arm_stats(res['image'])}).T
display(mm.round(1))
okT = np.array([res['text'][i]['forced_verdict'] == res['text'][i]['gold'] for i in mids])
okI = np.array([res['image'][i]['forced_verdict'] == res['image'][i]['gold'] for i in mids])
b, c, p = mcnemar(okT, okI); print(f'paired: only text right {b}, only image right {c}, exact McNemar p = {p:.3f}')
print(f"[IMG] cited by the verifier on {np.mean([res['image'][i]['img_cited'] for i in mids]):.0%} of claims")
fig, ax = plt.subplots(figsize=(5.6, 3.2)); x = np.arange(3); w = .38
ax.bar(x - w/2, mm.loc['text only', ['accuracy %', 'coverage %', 'acc. answered %']].astype(float), w, label='text only', color='#8A93A3')
ax.bar(x + w/2, mm.loc['with image', ['accuracy %', 'coverage %', 'acc. answered %']].astype(float), w, label='with image', color='#0F8A8A')
ax.set_xticks(x, ['accuracy', 'coverage', 'acc. on answered']); ax.set_ylabel('%'); ax.set_ylim(0, 100)
ax.legend(frameon=False); ax.set_title(f'Multimodal pilot, {len(mids)} image claims'); plt.tight_layout(); plt.show()"""),
code("""changed = [i for i in mids if res['text'][i]['forced_verdict'] != res['image'][i]['forced_verdict']]
print(len(changed), 'claims where the image changed the forced verdict\\n')
for i in changed[:4]:
    t, im = res['text'][i], res['image'][i]
    print(f"[{i}] gold={t['gold']}: text {t['forced_verdict']} p={t['judge']['p_true']:.0f} → image {im['forced_verdict']} p={im['judge']['p_true']:.0f} "
          f"({'fixed' if im['forced_verdict']==im['gold'] else 'broke'})")
    print('  claim:', t['claim']); print('  image says:', dmap[i][:300]); print('  judge:', im['judge']['rationale'], '\\n')"""),

md("## 13. Clean up and summary"),
code("""stop_server(llm_server)
s = tab.loc['V-MAD (this notebook run)']; b0 = tab.loc['D2D/ED2D baseline (paper run)']
print(f"Part A  V-MAD (this run): accuracy {s['accuracy %']:.1f}% vs baseline {b0['accuracy %']:.1f}%; "
      f"coverage {s['coverage %']:.1f}%, accuracy on answered {s['acc. answered %']:.1f}%, "
      f"confident errors {s['confident errors']} (baseline {b0['confident errors']}); "
      f"{s['tokens/claim']:.0f} vs {b0['tokens/claim']:.0f} tokens/claim")
t_, i_ = mm.loc['text only'], mm.loc['with image']
print(f"Part B  image claims: text only {t_['accuracy %']:.1f}% vs with image {i_['accuracy %']:.1f}% accuracy; "
      f"confident errors {t_['confident errors']} vs {i_['confident errors']}")
json.dump({'partA': {k: (v if isinstance(v, str) else float(v)) for k, v in s.items()},
           'partB': {a: {k: (v if isinstance(v, str) else float(v)) for k, v in mm.loc[a].items()} for a in mm.index}},
          open(OUT / 'notebook_summary.json', 'w'), indent=1)
print('finished', datetime.datetime.now(datetime.timezone.utc).strftime('%Y-%m-%d %H:%M UTC'))"""),
]

nb = nbf.v4.new_notebook(cells=cells, metadata={
    "kernelspec": {"name": "python3", "display_name": "Python 3", "language": "python"},
    "language_info": {"name": "python"}})
nbf.write(nb, ROOT / "vmad_runpod_run.ipynb")
print("wrote vmad_runpod_run.ipynb with", len(cells), "cells")
