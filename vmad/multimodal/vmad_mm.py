"""Multimodal V-MAD pilot on the 61 Snopes25 claims that refer to a still image.

Both arms reuse the SAME archived atomic facts and web/Wikipedia evidence from the full
run (full_run/V_full.jsonl, retrieved 3 Dec 2026), so the only difference is the image:
  text   : debate -> verify -> decide on the archived evidence (text-only control)
  image  : the same, plus one extra evidence item [IMG] = the vision model's description
Serve Qwen2.5-14B-Instruct on localhost:8000 (served name `qwen14b`), then:
    python vmad_mm.py --arm text  --out mm_text.jsonl
    python vmad_mm.py --arm image --out mm_image.jsonl
"""
import argparse, json, sys, time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

HERE = Path(__file__).parent
sys.path.insert(0, str(HERE.parent))
import vmad_pipeline as vp  # noqa: E402


def fmt(ev):
    lines = []
    for r in ev:
        n = 1200 if r["id"] == "IMG" else 400
        lines.append(f"[{r['id']}] ({r['domain']}) {r['title']}: {r['text'][:n]}")
    return "\n".join(lines) or "(no evidence retrieved)"


def run(rec, desc, arm):
    vp._usage.calls = vp._usage.prompt = vp._usage.completion = 0
    t0 = time.time()
    ev = [dict(e) for e in rec["evidence"]]
    if arm == "image":
        ev.insert(0, {"id": "IMG", "domain": "claim image",
                      "title": "Description of the image the claim refers to (vision model)",
                      "text": desc})
    ev_txt = fmt(ev)
    facts = [f["fact"] for f in rec["facts"]]
    turns = vp.debate(rec["claim"], ev_txt)
    fl, al = vp.verify(rec["claim"], facts, ev_txt, turns)
    j = vp.decide(rec["claim"], ev_txt, fl, al, turns)
    return {"id": rec["id"], "gold": rec["gold"], "claim": rec["claim"], "arm": arm,
            "image_description": desc if arm == "image" else None,
            "facts": fl, "turns": turns, "assertions": al, "judge": j, "verdict": j["verdict"],
            "forced_verdict": "REAL" if j["p_true"] >= 50 else "FAKE",
            "decisive_frac": sum(f["label"] != "UNVERIFIABLE" for f in fl) / max(1, len(fl)),
            "img_cited": any("IMG" in map(str, x.get("evidence", [])) for x in fl + al),
            "llm_calls": vp._usage.calls, "prompt_tokens": vp._usage.prompt,
            "completion_tokens": vp._usage.completion, "seconds": round(time.time() - t0, 1)}


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--arm", choices=["text", "image"], required=True)
    ap.add_argument("--out", required=True)
    ap.add_argument("--workers", type=int, default=6)
    a = ap.parse_args()
    ids = [r["id"] for r in json.load(open(HERE / "image_claims.json"))]
    full = {json.loads(l)["id"]: json.loads(l) for l in open(HERE.parent / "full_run/V_full.jsonl")}
    desc = {d["id"]: d["text"] for d in json.load(open(HERE / "image_descriptions.json"))}
    out = Path(a.out)
    done = {json.loads(l)["id"] for l in out.open()} if out.exists() else set()
    todo = [full[i] for i in ids if i not in done]
    print(len(ids), "claims,", len(todo), "to run", flush=True)
    with ThreadPoolExecutor(a.workers) as ex, out.open("a") as fh:
        for r in ex.map(lambda rec: run(rec, desc.get(rec["id"], ""), a.arm), todo):
            fh.write(json.dumps(r, ensure_ascii=False) + "\n"); fh.flush()
            print(r["id"], r["gold"], r["forced_verdict"], r["verdict"], flush=True)
