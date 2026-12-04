"""Run Debate-to-Detect over a claim CSV in parallel; resumable JSONL output.

One line per finished claim: id, gold, verdict, scores, domain, evidence, summary,
transcript, prompt/completion tokens, LLM calls, seconds. Failed claims go to
<out>.errors.jsonl and are retried on the next run (they are not in <out>).

Usage (from the Debate-to-Detect folder, with /workspace/vmad.env sourced):
  python vmad/run_batch.py --input data/snopes25_448.csv --out runs/A_baseline.jsonl --workers 4
  python vmad/run_batch.py ... --limit 8          # pilot on the first 8 claims
"""
import argparse
import json
import os
import sys
import threading
import time
import traceback
from concurrent.futures import ThreadPoolExecutor, as_completed
from pathlib import Path

import pandas as pd

# The repo prints every debate turn from every worker thread. Silence stdout for the
# whole process and print progress to the real console via log().
CONSOLE = sys.stdout
sys.stdout = open(os.devnull, "w")


def log(msg):
    print(msg, file=CONSOLE, flush=True)


sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
import agent  # noqa: E402
from engine import Debate  # noqa: E402

# ---- per-thread token accounting: wrap the shared OpenAI client --------------
_usage = threading.local()
_orig_create = agent.client.chat.completions.create


def _counting_create(*args, **kwargs):
    resp = _orig_create(*args, **kwargs)
    u = getattr(resp, "usage", None)
    if u is not None and hasattr(_usage, "calls"):
        _usage.calls += 1
        _usage.prompt += u.prompt_tokens or 0
        _usage.completion += u.completion_tokens or 0
    return resp


agent.client.chat.completions.create = _counting_create


class BatchDebate(Debate):
    """Capture the result in memory instead of writing Results/*.json."""

    def _save(self, news_text, summary, scores, verdict):
        self.result = {"summary": summary, "scores": scores, "verdict": verdict}


def run_one(row, model, T):
    _usage.calls = _usage.prompt = _usage.completion = 0
    t0 = time.time()
    d = BatchDebate(model_name=model, T=T, sleep=0)
    d.run(news_text=row["claim"], news_path=Path(f"{row['id']}.txt"))
    if not hasattr(d, "result"):
        raise RuntimeError("debate finished without a verdict (AUTO_SAVE off?)")
    return {
        "id": row["id"],
        "gold": row["gold"],
        "verdict": d.result["verdict"],
        "scores": d.result["scores"],
        "claim": row["claim"],
        "domain": d.domain,
        "evidence": d.evidence_data,
        "summary": d.result["summary"],
        "transcript": d.transcript,
        "llm_calls": _usage.calls,
        "prompt_tokens": _usage.prompt,
        "completion_tokens": _usage.completion,
        "seconds": round(time.time() - t0, 1),
        "model": model,
        "T": T,
    }


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--input", required=True)
    ap.add_argument("--out", required=True)
    ap.add_argument("--workers", type=int, default=4)
    ap.add_argument("--limit", type=int, default=None, help="only the first N claims")
    ap.add_argument("--model", default="qwen14b")
    ap.add_argument("--T", type=float, default=1.0, help="debater temperature (repo default 1)")
    a = ap.parse_args()

    rows = pd.read_csv(a.input, dtype=str).to_dict("records")
    if a.limit:
        rows = rows[: a.limit]

    out = Path(a.out)
    out.parent.mkdir(parents=True, exist_ok=True)
    err = out.with_suffix(".errors.jsonl")
    done = set()
    if out.exists():
        done = {json.loads(l)["id"] for l in out.read_text().splitlines() if l.strip()}
    todo = [r for r in rows if r["id"] not in done]
    log(f"{len(rows)} claims, {len(done)} already done, {len(todo)} to run, {a.workers} workers")

    lock = threading.Lock()
    t_start, n_ok, n_err = time.time(), 0, 0
    with ThreadPoolExecutor(max_workers=a.workers) as ex:
        futs = {ex.submit(run_one, r, a.model, a.T): r for r in todo}
        for f in as_completed(futs):
            r = futs[f]
            try:
                rec = f.result()
                with lock, out.open("a") as fh:
                    fh.write(json.dumps(rec, ensure_ascii=False) + "\n")
                n_ok += 1
                ok = "✓" if rec["verdict"] == rec["gold"] else "✗"
                msg = f"{rec['verdict']:9s} gold={rec['gold']} {ok} {rec['seconds']:.0f}s"
            except Exception as e:  # keep going; failed claims are retried next run
                with lock, err.open("a") as fh:
                    fh.write(json.dumps({"id": r["id"], "error": repr(e),
                                         "trace": traceback.format_exc()}) + "\n")
                n_err += 1
                msg = f"ERROR {e!r}"[:120]
            el = time.time() - t_start
            n = n_ok + n_err
            eta = el / n * (len(todo) - n)
            log(f"[{n}/{len(todo)}] {r['id']} {msg} | elapsed {el/60:.1f}m, eta {eta/60:.1f}m")
    log(f"done: {n_ok} ok, {n_err} errors in {(time.time()-t_start)/60:.1f} min")


if __name__ == "__main__":
    main()
