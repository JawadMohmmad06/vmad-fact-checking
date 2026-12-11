"""Lean V-MAD: decompose -> retrieve -> debate -> verify -> decide (may abstain).

5 LLM calls per claim (vs ~30 for ED2D).

Per claim, one JSONL line with:
  facts            atomic facts with label SUPPORTED / CONTRADICTED / UNVERIFIABLE
  evidence         retrieved snippets (id, url, domain, title, text, source)
  assertions       debater assertions with verifier labels (unsupported-claim rate)
  judge            {verdict: REAL|FAKE|INSUFFICIENT, p_true: 0-100, rationale}
  forced_verdict   REAL/FAKE from p_true (system D: no abstention)
  decisive_frac    share of facts the evidence settles (V-MAD abstention signal)

Leakage guard: snopes.com and other fact-check sites/pages are excluded from evidence.
Known limitation: web search cannot be restricted to pages published before the claim.

Usage (from Debate-to-Detect folder, vmad.env sourced):
  python vmad/vmad_pipeline.py --input data/subset40.csv --out runs/V_vmad.jsonl --workers 8
"""
import argparse
import json
import re
import threading
import time
import traceback
from concurrent.futures import ThreadPoolExecutor, as_completed
from pathlib import Path
from urllib.parse import urlparse

import pandas as pd
import requests
from openai import OpenAI

client = OpenAI(base_url="http://localhost:8000/v1", api_key="EMPTY", timeout=600)
MODEL = "qwen14b"

FACTCHECK_DOMAINS = {
    "snopes.com", "politifact.com", "factcheck.org", "fullfact.org", "leadstories.com",
    "checkyourfact.com", "truthorfiction.com", "misbar.com", "boomlive.in", "logically.ai",
    "factcheck.afp.com", "healthfeedback.org", "climatefeedback.org", "sciencefeedback.co",
    "hoax-slayer.net", "factly.in", "altnews.in", "verafiles.org", "africacheck.org",
    "newschecker.in", "thequint.com", "vishvasnews.com", "mediabiasfactcheck.com",
}
FACTCHECK_URL = re.compile(r"fact[-_ ]?check|factcheck|/verify/|hoax|debunk", re.I)

_search_lock = threading.Lock()   # keep web search polite / avoid rate limits
_usage = threading.local()


# --------------------------------------------------------------------------- LLM
def llm(messages, temperature=0.0, max_tokens=800, json_mode=False):
    kw = {"response_format": {"type": "json_object"}} if json_mode else {}
    r = client.chat.completions.create(model=MODEL, messages=messages, temperature=temperature,
                                       max_tokens=max_tokens, seed=0, **kw)
    _usage.calls += 1
    _usage.prompt += r.usage.prompt_tokens
    _usage.completion += r.usage.completion_tokens
    return r.choices[0].message.content or ""


def llm_json(system, user, max_tokens=900):
    txt = llm([{"role": "system", "content": system}, {"role": "user", "content": user}],
              max_tokens=max_tokens, json_mode=True)
    try:
        return json.loads(txt)
    except json.JSONDecodeError:
        m = re.search(r"\{.*\}", txt, re.S)
        return json.loads(m.group(0)) if m else {}


# --------------------------------------------------------------------- 1 decompose
def decompose(claim):
    out = llm_json(
        "You split a news claim into atomic, independently checkable facts "
        "(who, what, when, where, numbers) and write web search queries to check them. "
        'Return JSON: {"facts": [str, ...] (1-4 items), "queries": [str, ...] (2-3 items)}. '
        "Queries must be neutral: do not include words like 'fake', 'hoax' or 'true'.",
        f"Claim: {claim}", max_tokens=400)
    facts = [f for f in out.get("facts", []) if isinstance(f, str) and f.strip()][:4] or [claim]
    queries = [q for q in out.get("queries", []) if isinstance(q, str) and q.strip()][:3] or [claim]
    return facts, queries


# ---------------------------------------------------------------------- 2 retrieve
def _blocked(url):
    host = (urlparse(url).hostname or "").lower().removeprefix("www.")
    return any(host == d or host.endswith("." + d) for d in FACTCHECK_DOMAINS) or bool(
        FACTCHECK_URL.search(url))


def web_search(query, n=6, tries=3):
    from ddgs import DDGS
    for attempt in range(tries):
        try:
            with _search_lock:
                res = list(DDGS().text(query, max_results=n))
                time.sleep(1.0)
            # Some ddgs backends return relative redirect links (e.g. /go/v1/...) whose real
            # host is unknown; the leakage guard cannot check them, so they are dropped.
            return [{"url": r.get("href", ""), "title": r.get("title", ""),
                     "text": r.get("body", ""), "source": "web"} for r in res
                    if urlparse(r.get("href", "")).scheme in ("http", "https")
                    and urlparse(r.get("href", "")).hostname]
        except Exception:
            time.sleep(2 * (attempt + 1))
    _usage.search_errors += 1
    return []


def wiki_search(query, n=3):
    try:
        r = requests.get("https://en.wikipedia.org/w/api.php", timeout=15,
                         headers={"User-Agent": "vmad-research/0.1"},
                         params={"action": "query", "list": "search", "srsearch": query,
                                 "srlimit": n, "format": "json"})
        hits = r.json()["query"]["search"]
        return [{"url": "https://en.wikipedia.org/wiki/" + h["title"].replace(" ", "_"),
                 "title": h["title"], "text": re.sub(r"<[^>]+>", "", h["snippet"]),
                 "source": "wikipedia"} for h in hits]
    except Exception:
        return []


def retrieve(queries, k=10):
    seen, ev = set(), []
    for q in queries:
        for r in web_search(q) + wiki_search(q):
            u = r["url"]
            if not u or u in seen:
                continue
            seen.add(u)
            if _blocked(u):
                _usage.blocked += 1
                continue
            r["domain"] = (urlparse(u).hostname or "").removeprefix("www.")
            ev.append(r)
    # prefer web results, keep wiki for coverage; cap total
    ev = sorted(ev, key=lambda r: r["source"] != "web")[:k]
    for i, r in enumerate(ev, 1):
        r["id"] = f"E{i}"
    return ev


def fmt_evidence(ev):
    if not ev:
        return "(no evidence retrieved)"
    return "\n".join(f"[{r['id']}] ({r['domain']}) {r['title']}: {r['text'][:400]}" for r in ev)


# ------------------------------------------------------------------------ 3 debate
def debate(claim, ev_txt):
    turns = {}
    for side, stance in (("TRUE", "the claim is TRUE"), ("FALSE", "the claim is FALSE")):
        turns[side] = llm([
            {"role": "system", "content":
                f"You are a debater arguing that {stance}. Use ONLY the evidence list. "
                "Cite evidence ids like [E2] after every factual statement. If the evidence "
                "does not support your side, say so honestly. Max 150 words."},
            {"role": "user", "content": f"Claim: {claim}\n\nEvidence:\n{ev_txt}"}],
            temperature=0.3, max_tokens=300)
    return turns


# ------------------------------------------------------------------------ 4 verify
def verify(claim, facts, ev_txt, turns):
    out = llm_json(
        "You are a strict fact-checker. Use ONLY the evidence list, not your own memory. "
        "SUPPORTED = evidence directly confirms it. CONTRADICTED = evidence directly "
        "contradicts it. UNVERIFIABLE = evidence is missing, vague or only related. "
        'Return JSON: {"facts": [{"fact": str, "label": str, "evidence": [ids]}], '
        '"assertions": [{"side": "TRUE"|"FALSE", "assertion": str, "label": str, '
        '"evidence": [ids]}]}. List at most 4 factual assertions per side.',
        f"Claim: {claim}\n\nAtomic facts:\n" + "\n".join(f"- {f}" for f in facts)
        + f"\n\nEvidence:\n{ev_txt}\n\nTRUE side said:\n{turns['TRUE']}\n\n"
          f"FALSE side said:\n{turns['FALSE']}", max_tokens=1200)

    def norm(lbl):
        lbl = str(lbl).upper()
        return next((x for x in ("SUPPORTED", "CONTRADICTED") if x in lbl), "UNVERIFIABLE")

    fl = [{"fact": f.get("fact", ""), "label": norm(f.get("label")), "evidence": f.get("evidence", [])}
          for f in out.get("facts", []) if isinstance(f, dict)]
    al = [{"side": str(a.get("side", "")).upper(), "assertion": a.get("assertion", ""),
           "label": norm(a.get("label")), "evidence": a.get("evidence", [])}
          for a in out.get("assertions", []) if isinstance(a, dict)]
    return fl or [{"fact": f, "label": "UNVERIFIABLE", "evidence": []} for f in facts], al


# ------------------------------------------------------------------------ 5 decide
def decide(claim, ev_txt, facts, assertions, turns):
    fact_txt = "\n".join(f"- {f['fact']} => {f['label']} {f['evidence']}" for f in facts)
    asr_txt = "\n".join(f"- [{a['side']}] {a['assertion']} => {a['label']}" for a in assertions) or "(none)"
    out = llm_json(
        "You are the judge in a fact-checking debate. Decide whether the claim is REAL or "
        "FAKE based on VERIFIED evidence. Rank verified evidence above persuasive style; "
        "ignore assertions labelled UNVERIFIABLE. If the evidence is weak, missing or "
        "conflicting for the central fact, answer INSUFFICIENT instead of guessing. "
        'Return JSON: {"verdict": "REAL"|"FAKE"|"INSUFFICIENT", '
        '"p_true": number 0-100 (your probability the claim is true, always give it), '
        '"rationale": str (max 60 words)}.',
        f"Claim: {claim}\n\nFact-check of the claim's atomic facts:\n{fact_txt}\n\n"
        f"Verified debater assertions:\n{asr_txt}\n\nEvidence:\n{ev_txt}\n\n"
        f"TRUE side:\n{turns['TRUE']}\n\nFALSE side:\n{turns['FALSE']}", max_tokens=300)
    v = str(out.get("verdict", "")).upper()
    v = "REAL" if "REAL" in v else "FAKE" if "FAKE" in v else "INSUFFICIENT"
    try:
        p = float(out.get("p_true", 50))
    except (TypeError, ValueError):
        p = 50.0
    return {"verdict": v, "p_true": max(0.0, min(100.0, p)), "rationale": out.get("rationale", "")}


# -------------------------------------------------------------------------- runner
def run_one(row):
    _usage.calls = _usage.prompt = _usage.completion = _usage.search_errors = _usage.blocked = 0
    t0 = time.time()
    claim = row["claim"]
    facts, queries = decompose(claim)
    ev = retrieve(queries)
    ev_txt = fmt_evidence(ev)
    turns = debate(claim, ev_txt)
    fl, al = verify(claim, facts, ev_txt, turns)
    j = decide(claim, ev_txt, fl, al, turns)
    decisive = sum(f["label"] != "UNVERIFIABLE" for f in fl) / max(1, len(fl))
    unsupported = (sum(a["label"] != "SUPPORTED" for a in al) / len(al)) if al else None
    return {
        "id": row["id"], "gold": row["gold"], "claim": claim, "queries": queries,
        "facts": fl, "evidence": ev, "turns": turns, "assertions": al, "judge": j,
        "verdict": j["verdict"],
        "forced_verdict": "REAL" if j["p_true"] >= 50 else "FAKE",
        "decisive_frac": decisive, "unsupported_rate": unsupported,
        "n_evidence": len(ev), "n_domains": len({e["domain"] for e in ev}),
        "n_blocked": _usage.blocked, "search_errors": _usage.search_errors,
        "llm_calls": _usage.calls, "prompt_tokens": _usage.prompt,
        "completion_tokens": _usage.completion, "seconds": round(time.time() - t0, 1),
    }


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--input", required=True)
    ap.add_argument("--out", required=True)
    ap.add_argument("--workers", type=int, default=8)
    ap.add_argument("--limit", type=int)
    a = ap.parse_args()
    rows = pd.read_csv(a.input, dtype=str).to_dict("records")[: a.limit]
    out = Path(a.out)
    out.parent.mkdir(parents=True, exist_ok=True)
    err = out.with_suffix(".errors.jsonl")
    done = {json.loads(l)["id"] for l in out.read_text().splitlines() if l.strip()} if out.exists() else set()
    todo = [r for r in rows if r["id"] not in done]
    print(f"{len(rows)} claims, {len(done)} done, {len(todo)} to run", flush=True)
    lock, t0, n = threading.Lock(), time.time(), 0
    with ThreadPoolExecutor(a.workers) as ex:
        futs = {ex.submit(run_one, r): r for r in todo}
        for f in as_completed(futs):
            r, n = futs[f], n + 1
            try:
                rec = f.result()
                with lock, out.open("a") as fh:
                    fh.write(json.dumps(rec, ensure_ascii=False) + "\n")
                msg = (f"{rec['verdict']:12s} p={rec['judge']['p_true']:.0f} gold={rec['gold']} "
                       f"ev={rec['n_evidence']} dec={rec['decisive_frac']:.2f} {rec['seconds']:.0f}s")
            except Exception as e:
                with lock, err.open("a") as fh:
                    fh.write(json.dumps({"id": r["id"], "error": repr(e),
                                         "trace": traceback.format_exc()}) + "\n")
                msg = f"ERROR {e!r}"[:120]
            print(f"[{n}/{len(todo)}] {r['id']} {msg} | {(time.time()-t0)/60:.1f}m", flush=True)


if __name__ == "__main__":
    main()
