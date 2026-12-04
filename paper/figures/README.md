# Figures

Both figures in the paper are vector PDFs exported from draw.io. The `.drawio` file next to each PDF is its editable source (open it at https://app.diagrams.net or in draw.io desktop).

| Figure | Source | Exported file | Used in |
|---|---|---|---|
| Fig. 1, V-MAD pipeline | `fig1_pipeline.drawio` | `fig1_pipeline.pdf` | Section III (Method) |
| Fig. 2, risk–coverage curves | `fig2_risk_coverage.drawio` | `fig2_risk_coverage.pdf` | Section V-B (Abstention) |

## How the figures were made (prompt / method)

**Generation with AI as draw.io XML.** The draw.io XML for both figures is written by `make_figures.py`. That script was written by Claude Opus 5.5 (Anthropic) in Claude Code. The prompt was:

> Write a Python script that generates the paper's figures as draw.io XML (.drawio). Fig. 1: the V-MAD pipeline as five numbered boxes, Decompose → Retrieve → Debate → Verify → Decide, with the input claim on the left and the three outputs REAL / FAKE / INSUFFICIENT under the Decide box. Fig. 2: risk–coverage curves computed from the raw run outputs (`vmad/full_run/A_full.jsonl`, `vmad/full_run/V_full.jsonl`) for the baseline score margin, V-MAD judge confidence and V-MAD evidence coverage, with a star for the judge's own abstention point. Use one shared palette and Helvetica for both figures.

- Fig. 1 is a diagram: its boxes, arrows and labels are fixed in the script.
- Fig. 2 is data-driven: every point on the curves is computed from the per-claim results of the full 448-claim run, so the figure always matches the numbers in the paper.

**Regenerate and export:**

```bash
python3 paper/figures/make_figures.py                       # writes the two .drawio files
/Applications/draw.io.app/Contents/MacOS/draw.io -x -f pdf --crop -o paper/figures/fig1_pipeline.pdf paper/figures/fig1_pipeline.drawio
/Applications/draw.io.app/Contents/MacOS/draw.io -x -f pdf --crop -o paper/figures/fig2_risk_coverage.pdf paper/figures/fig2_risk_coverage.drawio
```

## What was changed by hand

The generated XML was opened and exported with draw.io desktop, and each export was checked by eye. Problems found there were fixed in the generator and re-exported. The following changes were made after the first generated version:

1. **Fig. 2, broken curves.** The first export showed the curves stopping early or with gaps. Consecutive repeated points in the polylines break draw.io's rendering. Each curve now keeps only one point per 0.5 px step, and the curves run the full 0–1 coverage range.
2. **Fig. 2, legend position.** The legend first sat in the top-left corner, where the baseline curve crossed its text. It was moved to the empty band between the baseline curve and the V-MAD curves.
3. **Fig. 2, legend wording.** The star's label was shortened to "V-MAD abstains (70% cov., 8.3% risk)" so that it stays inside the plot frame.
4. **Fig. 2, data.** The curves were switched from the 40-claim pilot to all 448 claims. The baseline's one failed claim counts as wrong with a margin of 0, and risk is clipped at 0.5.
5. **Baseline name.** The legend uses "D2D/ED2D impl.", matching the paper text (the first draft said "ED2D-impl.").

Each change was made in `make_figures.py` and in the exported files, so regenerating the figures reproduces them exactly.

## Consistent style

Both figures use the same palette and font:

- Font: Helvetica.
- Colors: navy `#16213D`, teal `#0F8A8A`, orange `#E8A33B`, slate `#5B7A99`, grey `#8A93A3`, mint fill `#E8F0EE`.
- In Fig. 2, the baseline is grey (solid), V-MAD confidence is teal (dashed) and V-MAD evidence coverage is orange (dotted). The orange of the abstention star matches the INSUFFICIENT output in Fig. 1.
