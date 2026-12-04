"""Build an auto-refreshing HTML dashboard for the full 448-claim run.

Usage:  python3 vmad/dashboard.py full_run/
Reads   full_run/A_full.jsonl, full_run/V_full.jsonl (+ .errors.jsonl, *.log, history.json)
Writes  full_run/dashboard.html  (refreshes itself every 60 s in the browser)
Standard library only, so it runs on the Mac without extra installs.
"""
import html, json, math, sys, time
from pathlib import Path

N_TOTAL = 448
D = Path(sys.argv[1] if len(sys.argv) > 1 else "full_run")


def load(p):
    out = {}
    if p.exists():
        for l in p.read_text(errors="ignore").splitlines():
            try:
                r = json.loads(l); out[r["id"]] = r
            except Exception:
                pass
    return out


def nlines(p):
    return sum(1 for l in p.read_text(errors="ignore").splitlines() if l.strip()) if p.exists() else 0


def tail(p, n=15):
    if not p.exists():
        return "(no log yet)"
    lines = [l for l in p.read_text(errors="ignore").splitlines() if l.strip() and "Warning" not in l]
    return "\n".join(lines[-n:]) or "(empty)"


def mcnemar(b, c):  # exact two-sided
    n = b + c
    if n == 0:
        return 1.0
    k = min(b, c)
    p = sum(math.comb(n, i) for i in range(k + 1)) / 2 ** n
    return min(1.0, 2 * p)


def wilson(k, n):
    if n == 0:
        return (0, 0)
    z, ph = 1.96, k / n
    den = 1 + z * z / n
    c = (ph + z * z / (2 * n)) / den
    h = z * math.sqrt(ph * (1 - ph) / n + z * z / (4 * n * n)) / den
    return (c - h, c + h)


def f1s(gold, pred):
    out = {}
    for pos in ("REAL", "FAKE"):
        tp = sum(g == pos and p == pos for g, p in zip(gold, pred))
        fp = sum(g != pos and p == pos for g, p in zip(gold, pred))
        fn = sum(g == pos and p != pos for g, p in zip(gold, pred))
        P = tp / (tp + fp) if tp + fp else 0
        R = tp / (tp + fn) if tp + fn else 0
        out[pos] = (P, R, 2 * P * R / (P + R) if P + R else 0)
    return out


def pct(x):
    return f"{100 * x:.1f}%"


A, V = load(D / "A_full.jsonl"), load(D / "V_full.jsonl")
eA, eV = nlines(D / "A_full.errors.jsonl"), nlines(D / "V_full.errors.jsonl")
now = time.time()

# progress history -> rate and ETA
hist_p = D / "history.json"
hist = json.loads(hist_p.read_text()) if hist_p.exists() else []
hist.append([now, len(A), len(V)])
hist = hist[-200:]
hist_p.write_text(json.dumps(hist))


def eta(idx, n_done):
    old = [h for h in hist if now - h[0] <= 1800] or hist
    t0, n0 = old[0][0], old[0][idx]
    rate = (n_done - n0) / (now - t0) if now > t0 else 0  # claims / s
    if n_done >= N_TOTAL:
        return "done", rate
    if rate <= 0:
        return "measuring…", rate
    s = (N_TOTAL - n_done) / rate
    return f"~{int(s // 3600)} h {int(s % 3600 // 60)} min", rate


etaA, rA = eta(1, len(A))
etaV, rV = eta(2, len(V))
status_p = D / "status.txt"
status = status_p.read_text().strip() if status_p.exists() else "running"

# metrics
def sysrow(name, recs, key, abstain=False):
    n = len(recs)
    if n == 0:
        return None
    gold = [r["gold"] for r in recs]
    pred = [r[key] for r in recs]
    k = sum(g == p for g, p in zip(gold, pred))
    lo, hi = wilson(k, n)
    f = f1s(gold, pred)
    toks = sum(r.get("prompt_tokens", 0) + r.get("completion_tokens", 0) for r in recs) / n
    wrong = sum(p in ("REAL", "FAKE") and p != g for g, p in zip(gold, pred))
    ans = [(g, p) for g, p in zip(gold, pred) if p in ("REAL", "FAKE")]
    cov = len(ans) / n
    sel = sum(g == p for g, p in ans) / len(ans) if ans else 0
    return dict(name=name, n=n, acc=k / n, ci=(lo, hi), mf1=(f["REAL"][2] + f["FAKE"][2]) / 2,
                f=f, toks=toks, wrong=wrong, cov=cov, sel=sel, abstain=abstain)


Al, Vl = list(A.values()), list(V.values())
rows = [r for r in (sysrow("D2D/ED2D implementation (baseline)", Al, "verdict"),
                    sysrow("V-MAD, always answers", Vl, "forced_verdict"),
                    sysrow("V-MAD, may abstain", Vl, "verdict", True)) if r]

both = sorted(set(A) & set(V))
paired = ""
if both:
    okA = [A[i]["verdict"] == V[i]["gold"] for i in both]
    okV = [V[i]["forced_verdict"] == V[i]["gold"] for i in both]
    b = sum(v and not a for a, v in zip(okA, okV))
    c = sum(a and not v for a, v in zip(okA, okV))
    diff = (sum(okV) - sum(okA)) / len(both)
    p = mcnemar(b, c)
    verdict = ("statistically significant (p < 0.05)" if p < 0.05 else "not statistically significant yet")
    paired = (f"<p class='big'>{'+' if diff >= 0 else ''}{100 * diff:.1f} pts</p>"
              f"<p>V-MAD minus baseline accuracy on the <b>{len(both)}</b> claims both have finished. "
              f"V-MAD alone right on <b>{b}</b>, baseline alone on <b>{c}</b>. Exact McNemar p = <b>{p:.3g}</b>: {verdict}.</p>")
else:
    paired = "<p class='muted'>Waiting for claims that both systems have finished.</p>"

e = html.escape


def bar(n, label, err, eta_s, rate):
    w = 100 * n / N_TOTAL
    return (f"<div class='prog'><div class='prow'><b>{e(label)}</b><span>{n} / {N_TOTAL} · {err} errors · ETA {eta_s}"
            f"{f' · {rate * 3600:.0f} claims/h' if rate > 0 else ''}</span></div>"
            f"<div class='track'><div class='fill' style='width:{w:.1f}%'></div></div></div>")


table = "".join(
    f"<tr><td>{e(r['name'])}</td><td>{r['n']}</td><td>{pct(r['cov'])}</td>"
    f"<td><b>{pct(r['sel'] if r['abstain'] else r['acc'])}</b>"
    f"{'' if r['abstain'] else f' <span class=muted>[{pct(r[chr(99)+chr(105)][0])}, {pct(r[chr(99)+chr(105)][1])}]</span>'}</td>"
    f"<td>{'—' if r['abstain'] else pct(r['mf1'])}</td><td>{r['wrong']}</td><td>{r['toks']:,.0f}</td></tr>"
    for r in rows)

cls = "".join(
    f"<tr><td>{e(r['name'])}</td>" + "".join(
        f"<td>{pct(r['f'][c][0])} / {pct(r['f'][c][1])} / {pct(r['f'][c][2])}</td>" for c in ("REAL", "FAKE")) + "</tr>"
    for r in rows if not r["abstain"])

recent_ids = list(V)[-12:][::-1]
recent = "".join(
    f"<tr><td class='claim'>{e(V[i]['claim'][:140])}</td><td>{V[i]['gold']}</td>"
    f"<td class='{'ok' if A.get(i, {}).get('verdict') == V[i]['gold'] else 'bad' if i in A else ''}'>{A[i]['verdict'] if i in A else '…'}</td>"
    f"<td class='{'ok' if V[i]['forced_verdict'] == V[i]['gold'] else 'bad'}'>{V[i]['forced_verdict']}</td>"
    f"<td>{'abstain' if V[i]['verdict'] == 'INSUFFICIENT' else 'answered'}</td></tr>"
    for i in recent_ids)

page = f"""<!doctype html><html lang="en"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<meta http-equiv="refresh" content="60"><title>V-MAD Full Run</title>
<style>
:root{{--bg:#F6F8F9;--card:#FFFFFF;--ink:#16213D;--muted:#5E6675;--line:#D5DBE0;--teal:#0F8A8A;--orange:#B8741A;--bad:#B4442F;--track:#E3E8EC}}
@media (prefers-color-scheme:dark){{:root{{--bg:#0F1526;--card:#18213A;--ink:#E8EDF2;--muted:#A3AEBD;--line:#2C3756;--teal:#3DBDBD;--orange:#E8A33B;--bad:#E27A65;--track:#2C3756}}}}
*{{box-sizing:border-box}}body{{margin:0;background:var(--bg);color:var(--ink);font:15px/1.5 -apple-system,Segoe UI,Helvetica,Arial,sans-serif}}
main{{max-width:1100px;margin:0 auto;padding:28px 16px 60px}}
h1{{margin:0;font-size:28px}}h2{{font-size:18px;margin:0 0 12px}}
.sub{{color:var(--muted);margin:4px 0 22px}}
.card{{background:var(--card);border:1px solid var(--line);border-radius:12px;padding:18px 20px;margin-bottom:18px}}
.grid{{display:grid;grid-template-columns:1fr 1fr;gap:18px}}@media(max-width:760px){{.grid{{grid-template-columns:1fr}}}}
.prog{{margin:8px 0 14px}}.prow{{display:flex;justify-content:space-between;gap:12px;flex-wrap:wrap}}.prow span{{color:var(--muted)}}
.track{{height:10px;background:var(--track);border-radius:6px;overflow:hidden;margin-top:6px}}.fill{{height:100%;background:var(--teal)}}
table{{width:100%;border-collapse:collapse}}th,td{{text-align:left;padding:7px 8px;border-bottom:1px solid var(--line);vertical-align:top}}
th{{color:var(--muted);font-weight:600;font-size:13px}}.scroll{{overflow-x:auto}}
.muted{{color:var(--muted)}}.big{{font-size:34px;font-weight:700;margin:0;color:var(--teal)}}
.ok{{color:var(--teal);font-weight:600}}.bad{{color:var(--bad);font-weight:600}}.claim{{max-width:460px}}
.pill{{display:inline-block;padding:2px 10px;border-radius:20px;background:var(--track);font-size:13px;font-weight:600}}
pre{{white-space:pre-wrap;word-break:break-word;font-size:12px;background:var(--bg);border:1px solid var(--line);border-radius:8px;padding:10px;max-height:300px;overflow:auto;margin:0}}
</style></head><body><main>
<h1>V-MAD full run: Snopes25, 448 claims</h1>
<p class="sub"><span class="pill">{e(status)}</span> · last updated {time.strftime('%Y-%m-%d %H:%M:%S')} · Qwen2.5-14B-Instruct on one A40 · page refreshes every minute</p>
<div class="card"><h2>Progress</h2>{bar(len(A), 'Baseline (D2D/ED2D code)', eA, etaA, rA)}{bar(len(V), 'V-MAD', eV, etaV, rV)}</div>
<div class="grid">
<div class="card"><h2>Head-to-head so far</h2>{paired}</div>
<div class="card"><h2>How to read this</h2><p class="muted">Accuracy counts baseline ties as wrong. The interval is a 95% Wilson interval.
"May abstain" accuracy is measured only on the claims V-MAD answered; coverage is the share answered.
Numbers change as claims finish. Only the final numbers belong in the paper.</p></div>
</div>
<div class="card"><h2>Results on finished claims</h2><div class="scroll"><table>
<tr><th>System</th><th>Claims</th><th>Coverage</th><th>Accuracy [95% CI]</th><th>Macro-F1</th><th>Confident errors</th><th>Tokens / claim</th></tr>{table}</table></div></div>
<div class="card"><h2>Per class: precision / recall / F1</h2><div class="scroll"><table><tr><th>System</th><th>REAL</th><th>FAKE</th></tr>{cls}</table></div></div>
<div class="card"><h2>Latest V-MAD claims</h2><div class="scroll"><table><tr><th>Claim</th><th>Gold</th><th>Baseline</th><th>V-MAD</th><th>Abstain?</th></tr>{recent}</table></div></div>
<div class="grid">
<div class="card"><h2>Baseline log (tail)</h2><pre>{e(tail(D / 'A_full.log'))}</pre></div>
<div class="card"><h2>V-MAD log (tail)</h2><pre>{e(tail(D / 'V_full.log'))}</pre></div>
</div>
</main></body></html>"""
(D / "dashboard.html").write_text(page)
print(f"dashboard: A {len(A)}/{N_TOTAL}  V {len(V)}/{N_TOTAL}  -> {D / 'dashboard.html'}")
