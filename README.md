# V-MAD: Evidence-Grounded Multi-Agent Debate with Claim-Level Verification and Abstention

V-MAD is a fake-news detector. It breaks a claim into atomic facts, retrieves web and Wikipedia evidence (fact-checking sites are blocked to prevent leakage), runs a short debate, checks every debater assertion against the evidence, and lets the judge **abstain** when the evidence is insufficient. It is compared with the ED2D debate baseline on all 448 True/False claims of **Snopes25** (252 FAKE, 196 REAL), using the same local LLM (Qwen2.5-14B-Instruct served with vLLM on one A40 GPU) for every agent.

**Paper:** [`paper/main.pdf`](paper/main.pdf) (IEEE conference format, 5 pages) · **Summary:** [`V-MAD_Project_Summary.pdf`](V-MAD_Project_Summary.pdf) · **Slides:** [`V-MAD_Full_Results.pptx`](V-MAD_Full_Results.pptx)

## Results (n = 448)

| System | Coverage | Accuracy [95% CI] | Macro-F1 | Confident errors | Tokens / claim | LLM calls / claim |
|---|---|---|---|---|---|---|
| ED2D baseline | 100% | 55.6% [51.1, 60.3] | 54.7 | 198 (+1 failed) | 95,652 | 30 |
| V-MAD, forced verdict | 100% | **83.0%** [79.5, 86.6] | **82.8** | 76 | 5,029 | 5 |
| V-MAD with abstention | 69.6% | 91.7% on answered | — | **26** | 5,029 | 5 |

- V-MAD vs. baseline: **+27.5 points** [+21.9, +32.8], McNemar exact p = 1.5 × 10⁻²⁰ (V-MAD alone right on 155 claims, baseline alone on 32).
- Risk–coverage (AURC, lower is better): baseline 0.371, V-MAD by judge confidence **0.078**, V-MAD by evidence coverage 0.119.
- About 19× fewer tokens and 4× less time per claim than the baseline.
- The baseline failed on one claim (context overflow); it is counted as wrong.
- Bootstrap CIs use 10,000 resamples. Known limitation: web search could not be restricted to pages published before each claim.

![Risk–coverage curves](vmad/report_full/risk_coverage_448.png)

## Repository layout

```
paper/                    LaTeX source (main.tex, refs.bib), compiled main.pdf, figures
  figures/                make_figures.py + editable draw.io figures
vmad/
  snopes25_448.csv        frozen test set (claim, date, gold label, Snopes URL)
  subset40.csv            40-claim pilot subset
  make_testset.py         builds the test set from Snopes25 (drops the Snopes article text)
  vmad_pipeline.py        V-MAD: decompose -> retrieve -> debate -> verify -> decide
  run_batch.py            runs the ED2D baseline over a CSV (resumable JSONL output)
  score.py, analyze.py    scoring and pilot analysis
  full_stats.py           final statistics (bootstrap, McNemar, risk–coverage, AURC)
  full_extras.py          extra numbers + the paper's risk–coverage figure
  dashboard.py            HTML progress dashboard used during the run
  full_run/               raw outputs of the full run: A_full.jsonl (baseline),
                          V_full.jsonl (V-MAD, with evidence, facts, assertions, judge),
                          run logs and dashboard_final.html
  report_full/            stats.json, extras.json, risk–coverage figure
  runs/, report/          40-claim pilot outputs
SUMMARY.md                project summary and checklist
```

## Reproducing

1. Serve Qwen2.5-14B-Instruct with vLLM on `localhost:8000` (OpenAI-compatible API).
2. Clone the ED2D (Debate-to-Detect) code and copy `vmad/` into it.
3. Baseline: `python vmad/run_batch.py --input vmad/snopes25_448.csv --out runs/A_full.jsonl --workers 4`
4. V-MAD: `python vmad/vmad_pipeline.py --input vmad/snopes25_448.csv --out runs/V_full.jsonl --workers 8`
5. Statistics: `python vmad/full_stats.py runs/A_full.jsonl runs/V_full.jsonl runs/A_full.errors.jsonl > report_full/stats.json`
6. Extras and figure: `cd vmad && python full_extras.py full_run report_full ../paper/fig_risk_coverage.pdf`

Python packages: `openai`, `requests`, `pandas`, `numpy`, `matplotlib` (plus the ED2D repo's own requirements for the baseline).

## Data

Claims and labels come from the Snopes25 benchmark released with ED2D. Only the claim text is given to the systems; the Snopes fact-check article is never used as evidence.
