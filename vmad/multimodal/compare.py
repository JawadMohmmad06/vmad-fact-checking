"""Compare the text-only and image arms of the multimodal pilot (same 61 claims, same evidence).
Usage: python compare.py   -> prints a table and writes mm_results.json
"""
import json, math
from pathlib import Path
HERE = Path(__file__).parent

def load(f):
    return {json.loads(l)["id"]: json.loads(l) for l in open(HERE / f)}

def stats(rs):
    n = len(rs)
    acc = sum(r["forced_verdict"] == r["gold"] for r in rs) / n
    ans = [r for r in rs if r["verdict"] != "INSUFFICIENT"]
    conf_err = sum(r["verdict"] != r["gold"] for r in ans)
    by = {g: [r for r in rs if r["gold"] == g] for g in ("REAL", "FAKE")}
    return {"n": n, "accuracy": round(100 * acc, 1),
            "acc_REAL": f"{sum(r['forced_verdict']=='REAL' for r in by['REAL'])}/{len(by['REAL'])}",
            "acc_FAKE": f"{sum(r['forced_verdict']=='FAKE' for r in by['FAKE'])}/{len(by['FAKE'])}",
            "coverage": round(100 * len(ans) / n, 1),
            "acc_answered": round(100 * (len(ans) - conf_err) / max(1, len(ans)), 1),
            "confident_errors": conf_err,
            "tokens_per_claim": round(sum(r["prompt_tokens"] + r["completion_tokens"] for r in rs) / n)}

def mcnemar(a, b):
    b01 = sum(a[i]["forced_verdict"] == a[i]["gold"] and b[i]["forced_verdict"] != b[i]["gold"] for i in a)
    b10 = sum(a[i]["forced_verdict"] != a[i]["gold"] and b[i]["forced_verdict"] == b[i]["gold"] for i in a)
    n, k = b01 + b10, min(b01, b10)
    p = min(1.0, 2 * sum(math.comb(n, j) for j in range(k + 1)) / 2 ** n) if n else 1.0
    return {"text_only_right": b01, "image_only_right": b10, "exact_p": round(p, 4)}

full = {json.loads(l)["id"]: json.loads(l) for l in open(HERE.parent / "full_run/V_full.jsonl")}
t, i = load("mm_text.jsonl"), load("mm_image.jsonl")
ids = sorted(set(t) & set(i))
orig = [dict(full[x], prompt_tokens=full[x]["prompt_tokens"], completion_tokens=full[x]["completion_tokens"]) for x in ids]
res = {"original_full_run": stats(orig), "text_only": stats([t[x] for x in ids]),
       "with_image": stats([i[x] for x in ids]),
       "paired": mcnemar({x: t[x] for x in ids}, {x: i[x] for x in ids}),
       "img_cited_share": round(100 * sum(i[x]["img_cited"] for x in ids) / len(ids), 1)}
json.dump(res, open(HERE / "mm_results.json", "w"), indent=1)
for k, v in res.items():
    print(k, v)
