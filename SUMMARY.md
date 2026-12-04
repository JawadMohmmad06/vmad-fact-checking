# V-MAD: project summary

## What we did

We built **V-MAD**, a fake-news checker in which AI agents debate a claim using real web evidence. It checks each factual statement the agents make and is allowed to answer **"insufficient evidence"** instead of guessing. We compared it with the existing debate system from the ED2D/D2D authors on all 448 true/false Snopes claims in the Snopes25 benchmark.

## How it works

For each claim, one open model (Qwen2.5-14B-Instruct, running on a rented GPU) plays five roles:

1. **Decompose**: split the claim into 1–4 checkable facts and write 2–3 neutral search queries.
2. **Retrieve**: web search plus Wikipedia, keeping up to 10 snippets. Snopes and 22 other fact-check sites are blocked so the system can't simply copy the answer.
3. **Debate**: a TRUE agent and a FALSE agent each argue, and must cite an evidence id after every fact.
4. **Verify**: a fact-checker labels every claim fact and every debater statement as Supported, Contradicted or Unverifiable.
5. **Decide**: a judge weighs the *verified* evidence (not style) and returns REAL, FAKE or INSUFFICIENT, plus a probability.

That's 5 LLM calls per claim. The baseline uses about 30.

## Results (all 448 claims: 196 true, 252 false; same model for both systems)

| | Baseline (D2D/ED2D code) | V-MAD (always answers) | V-MAD (may abstain) |
|---|---|---|---|
| Accuracy | 55.6% | **83.0%** | 91.7% on the 70% it answered |
| 95% confidence interval | 51.1–60.3% | 79.5–86.6% | |
| Confidently wrong verdicts | 198 (+1 failed claim) | 76 | **26** |
| Tokens per claim | 95,652 | **5,029** (19× fewer) | 5,029 |
| Time per claim | 619 s | **152 s** | 152 s |

- The +27.5-point gain is **statistically significant** (McNemar p = 1.5 × 10⁻²⁰; 95% CI +21.9 to +32.8 points). V-MAD alone was right on 155 claims; the baseline alone on 32.
- The baseline crashed on one claim (its debate ran past the 32K-token limit). We count that claim as wrong for the baseline.
- Abstention removed 50 of 76 errors but skipped 30% of claims. On 86 of the 136 skipped claims the forced answer would have been right, so it still abstains too often.
- **Negative result:** we expected errors to happen where evidence was thin. They didn't: on the 105 thin-evidence claims V-MAD scored 81%, about the same as on the rest (84%). 89 of those 105 claims were false, so "no evidence" is itself a clue that a claim is fake. A plain confidence threshold therefore beat our evidence-based abstention score (AURC 0.078 vs 0.119; baseline 0.371).
- An earlier 40-claim pilot showed the same direction (80.0% vs 62.5%) but was too small to be significant.

## How it compares with other work

| System | Evidence | Checks agents' own statements | Can abstain | Notes |
|---|---|---|---|---|
| D2D (EMNLP 2025) | Model knowledge only | — | No (public code: ties → "uncertain") | 5-stage debate with judges' scores |
| ED2D (AAAI 2026) | Wikipedia | — | No | Added retrieval; introduced Snopes25; studied persuasion |
| TruEDebate (SIGIR 2025) | — | — | — | Debate plus synthesis and analysis agents |
| PROClaim (arXiv 2026) | Progressive RAG, courtroom roles | — | Yes (inconclusive) | Reports judges over-produce inconclusive/refute verdicts |
| Tool-MAD (arXiv 2026) | Multiple retrieval tools | — | — | Fact verification with tool-augmented debaters |
| **V-MAD (ours)** | Multi-source web + Wikipedia, fact-check sites blocked | **Yes** | **Yes**, evaluated with risk–coverage | 5 calls per claim |

"—" means I didn't confirm it from the sources I checked. Don't fill these cells in the paper without reading the paper.

## Novelty (stated carefully)

As far as we know, no prior debate-based detector **both** checks the debaters' own statements against retrieved evidence **and** evaluates abstention with risk–coverage curves on news claims. The paper says "we are not aware of", not "first ever". It also reports that the specific evidence-coverage abstention idea did *not* work, and explains why. That negative result is a finding in its own right.

## Before you submit: checklist

1. **Author names and affiliations:** `paper/main.tex` still has placeholders.
2. **Compile:** `paper/main.pdf` was built locally with Tectonic. To use Overleaf, upload `paper/main.tex`, `paper/refs.bib` and `paper/fig_risk_coverage.pdf` and compile with pdfLaTeX + BibTeX.
3. **Numbers from your proposal that I didn't use:** ED2D's 77.90% accuracy, the 42.0% vs 59.6% user-study result, and PROCLAIM's 211K tokens and 7.5-point drop. I couldn't confirm these myself, so the paper leaves them out. If you check them in the original papers, you can add them with citations.
4. **GKMAD and FC-MAD:** I couldn't find papers with these names, so they're not cited. Add them only with a correct reference.
5. **Is the paper strong enough?** The full 448-claim run is now done and the gain is significant. Reviewers will still ask for date-restricted search (to rule out later news leaking the answer), ablations B and C, and a second dataset.

## Files

- `paper/main.tex`, `paper/refs.bib`, `paper/fig_risk_coverage.pdf`: the IEEE conference paper
- `vmad/`: all code (`vmad_pipeline.py`, `run_batch.py`, `analyze.py`, `score.py`, `make_testset.py`), data subsets, and raw outputs in `runs/`
- `vmad/report_full/`: full-run results (`stats.json`, `extras.json`, `results.md`, risk–coverage plot)
- `vmad/full_run/`: raw full-run outputs, logs, run manifests and `dashboard.html`
- `vmad/report/`: the earlier 40-claim pilot results
- `PAPER_DRAFT.md`: earlier plain-text draft (superseded by `paper/main.tex`)
