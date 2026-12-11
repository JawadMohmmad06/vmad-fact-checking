# V-MAD: Evidence-Grounded Multi-Agent Debate with Claim-Level Verification and Abstention

V-MAD (Verified Multi-Agent Debate) is a fake-news detector. It breaks a claim into atomic facts and retrieves web and Wikipedia evidence, with fact-checking sites blocked to prevent leakage. It then runs a short debate, checks every debater assertion against the evidence, and lets the judge **abstain** when the evidence is insufficient.

It is compared with the public D2D/ED2D (Debate-to-Detect) implementation on all 448 True/False claims of **Snopes25** (252 FAKE, 196 REAL). Every agent in both systems uses the same local LLM, Qwen2.5-14B-Instruct, served with vLLM on one A40 GPU.

- **Paper:** IEEE Access format, LaTeX in [`paper/`](paper/).
- **Results notebook, with saved outputs:** [`vmad_results.ipynb`](vmad_results.ipynb), also [open in Colab](https://colab.research.google.com/github/JawadMohmmad06/vmad-fact-checking/blob/main/vmad_results.ipynb).
- **Live-run notebook (GPU, RunPod), with saved outputs:** [`vmad_runpod_run.ipynb`](vmad_runpod_run.ipynb). It starts the LLM servers and runs V-MAD on all 448 claims, then the multimodal image pilot, step by step. Re-run on 11 Dec 2026 with fresh web search: V-MAD 82.8% accuracy (paper run 83.0%), 22 confident errors, 0 fact-check snippets leaked; image pilot 78.7% text-only vs 82.0% with image (McNemar p = 0.77, not significant).
- **Summary:** [`V-MAD_Project_Summary.pdf`](V-MAD_Project_Summary.pdf).
- **Slides:** [`V-MAD_Full_Results.pptx`](V-MAD_Full_Results.pptx).

## Results (n = 448)

| System | Coverage | Accuracy [95% CI] | Macro-F1 | Confident errors | Tokens / claim | LLM calls / claim |
|---|---|---|---|---|---|---|
| D2D/ED2D implementation | 100% | 55.6% [51.1, 60.3] | 54.7 | 198 (+1 failed) | 95,652 | 30 |
| V-MAD, forced verdict | 100% | **83.0%** [79.5, 86.6] | **82.8** | 76 | 5,029 | 5 |
| V-MAD with abstention | 69.6% | 91.7% on answered | — | **26** | 5,029 | 5 |

- **V-MAD vs. baseline:** **+27.5 points** [+21.9, +32.8], exact McNemar p = 1.5 × 10⁻²⁰. V-MAD alone was right on 155 claims, the baseline alone on 32.
- **ROC-AUC:** V-MAD 0.900 [0.870, 0.926], baseline 0.577 [0.525, 0.627].
- **Risk–coverage (AURC, lower is better):**
  - baseline 0.371 [0.308, 0.426]
  - V-MAD by judge confidence **0.078** [0.051, 0.110]
  - V-MAD by evidence coverage 0.119 [0.081, 0.154]
- **Cost:** about 19× fewer tokens and 4× less time per claim than the baseline.
- **Failed claim:** the baseline failed on one claim (context overflow), which is counted as wrong.
- **Statistics:** bootstrap CIs use 10,000 resamples with seed 0.
- **Known limitation:** web search could not be restricted to pages published before each claim.

![Risk–coverage curves](vmad/report_full/risk_coverage_448.png)

## Multimodal pilot (image claims, 10 Dec 2026)

A new **Look** step has Qwen2.5-VL-7B describe the image a claim refers to. The description is added as one extra evidence item, `[IMG]`.

- **Data:** the 61 Snopes25 claims about a still image.
- **Fair comparison:** both arms reuse the same archived web evidence, so the image is the only difference.
- **Result:** no gain.
  - Accuracy: 80.3% text only vs 78.7% with the image (p = 1.0).
  - Confident errors rose from 4 to 9.
  - The 7B vision model sometimes misses details, for example the smoke plume in a 9/11 satellite photo, and the judge trusts its description.
- **Details:** [`vmad/multimodal/README.md`](vmad/multimodal/README.md).

## Presentation

[`presentation/`](presentation/) contains everything for the talk:
- the slide deck, `V-MAD_Presentation.pptx` (17 slides, with speaker notes);
- PNG figures: the pipeline diagram, risk–coverage curves and result charts;
- CSV result tables;
- the scripts that rebuild them: `make_charts.py` and `build_deck.js`.

## Where each paper result comes from

| Paper item | Notebook section | Script / file |
|---|---|---|
| Table I, Section V-A (accuracy, CIs, macro-F1, McNemar, paired bootstrap) | 4 | `vmad/full_stats.py` → `vmad/report_full/stats.json` |
| Confusion counts (Section V-A) | 5 | `vmad/full_extras.py` → `extras.json` |
| ROC-AUC (Section V-A) | 6, 7 | `vmad/aurc_ci.py` → `aurc_ci.json` |
| Section V-B, Table II (abstention, AURC with CIs, risk at 80% / 50%) | 7 | `full_stats.py`, `aurc_ci.py`, `full_extras.py` |
| Fig. 1 (pipeline) | — | `paper/figures/make_figures.py` → `fig1_pipeline.drawio` / `.pdf` |
| Fig. 2 (risk–coverage) | 7 | `paper/figures/make_figures.py` → `fig2_risk_coverage.drawio` / `.pdf` |
| Section V-C (evidence, verifier labels) | 8 | `full_extras.py` |
| Section V-D (error analysis, example claim snopes25-0793) | 8, 10 | `full_extras.py` |
| Cost per claim | 9 | `full_stats.py` |

All of them are computed from the raw per-claim outputs in `vmad/full_run/A_full.jsonl` (baseline) and `vmad/full_run/V_full.jsonl` (V-MAD).

## Environment and hardware

| | Analysis (notebook, statistics, figures) | LLM runs |
|---|---|---|
| Hardware | any CPU (built on an Apple-silicon Mac); under 2 minutes | 1 × NVIDIA A40 48 GB on RunPod; the baseline and V-MAD ran concurrently |
| Python | 3.14 | 3 (pod virtual environment; minor version not recorded) |
| Packages | numpy 2.5, pandas 3.1, matplotlib 3.11, nbclient | vLLM 0.34, torch 2.14 (CUDA 13), openai ≥ 1.0, ddgs, requests |
| Model | — | Qwen2.5-14B-Instruct, bfloat16, 32K context |

- `requirements.txt` lists the packages.
- `configs/full_run.yaml` records every run setting: model, temperatures, seeds, retrieval limits, leakage guard, workers and tie rules.
- Figures are exported with draw.io desktop.

## How to run

**Reproduce every number and figure from the saved outputs (CPU):**

```bash
pip install -r requirements.txt   # or just numpy pandas matplotlib jupyter
jupyter notebook vmad_results.ipynb
python vmad/full_stats.py vmad/full_run/A_full.jsonl vmad/full_run/V_full.jsonl vmad/full_run/A_full.errors.jsonl > vmad/report_full/stats.json
cd vmad && python full_extras.py full_run report_full report_full/risk_coverage_448.pdf && python aurc_ci.py full_run report_full
```

**Re-run the LLM systems (GPU):**

1. Serve Qwen2.5-14B-Instruct with vLLM on `localhost:8000`, with served model name `qwen14b` and `--max-model-len 32768`.
2. Clone the Debate-to-Detect (D2D/ED2D) code and copy `vmad/` into it.
3. Baseline: `python vmad/run_batch.py --input vmad/snopes25_448.csv --out runs/A_full.jsonl --workers 10`
4. V-MAD: `python vmad/vmad_pipeline.py --input vmad/snopes25_448.csv --out runs/V_full.jsonl --workers 6`

Live web search changes over time. Every snippet retrieved on 3 December 2026 is archived in `V_full.jsonl`, so the analysis does not depend on re-running the search.

**Rebuild the paper figures:** see [`paper/figures/README.md`](paper/figures/README.md).

**Rebuild the notebook:** `python vmad/build_notebook.py`.

## Repository layout

```
vmad_results.ipynb        analysis notebook with saved outputs (every paper number and figure)
vmad_runpod_run.ipynb     live GPU run of V-MAD (448 claims) and multimodal V-MAD, with saved outputs
requirements.txt          Python packages
configs/full_run.yaml     all settings of the full run
paper/                    IEEE Access LaTeX source (main.tex, refs.bib, ieeeaccess.cls + fonts)
  figures/                make_figures.py, .drawio sources, exported vector PDFs, README.md
  old/                    the earlier IEEE conference versions of the paper
vmad/
  snopes25_448.csv        frozen test set (claim, date, gold label, Snopes URL)
  subset40.csv            40-claim pilot subset
  make_testset.py         builds the test set from Snopes25 (drops the Snopes article text)
  vmad_pipeline.py        V-MAD: decompose -> retrieve -> debate -> verify -> decide
  run_batch.py            runs the D2D/ED2D baseline over a CSV (resumable JSONL output)
  score.py, analyze.py    scoring and pilot analysis
  full_stats.py           final statistics (bootstrap, McNemar, risk–coverage, AURC)
  full_extras.py          extra numbers for the paper
  aurc_ci.py              bootstrap CIs for AURC and ROC-AUC
  build_notebook.py       builds and executes vmad_results.ipynb
  build_runpod_notebook.py  writes vmad_runpod_run.ipynb (run it on a GPU with papermill)
  notebook_run/           outputs of the live notebook run (V-MAD JSONL, image descriptions, both image arms)
  dashboard.py, sync_full.sh   progress dashboard used during the run
  full_run/               raw outputs of the full run and run logs
  report_full/            stats.json, extras.json, aurc_ci.json, risk–coverage figure
  runs/, report/          40-claim pilot outputs
  multimodal/             image-claim pilot: get_images, describe_images (Qwen2.5-VL-7B), vmad_mm, compare, outputs
presentation/             slide deck, figures (PNG), result tables (CSV) and the scripts that build them
SUMMARY.md                project summary and checklist
```

## Data

Claims and labels come from the Snopes25 benchmark released with ED2D. Only the claim text is given to the systems; the Snopes fact-check article is never used as evidence.
