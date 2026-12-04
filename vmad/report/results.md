# Preliminary results (n = 40 Snopes25 claims: 20 FAKE, 20 REAL)

Model: Qwen2.5-14B-Instruct (local vLLM) for every agent. Same claims for all systems.

## Detection

| System | Coverage | Accuracy (95% CI) | Macro-F1 | Confident errors | Tokens / claim | Seconds / claim |
|---|---|---|---|---|---|---|
| A ED2D (Wikipedia, binary; tie = wrong) | 100% | 62.5% [47.5%, 77.5%] | 63.1% | 14 (+1 ties) | 96,947 | 402 |
| D V-MAD forced verdict | 100% | 80.0% [67.5%, 92.5%] | 80.0% | 8 | 5,612 | 129 |
| E V-MAD + abstention | 55.0% | 86.4% on answered | – | 3 | 5,612 | 129 |

McNemar exact test A vs D: A-only correct 3, D-only correct 10, p = 0.092.

## Selective prediction (risk vs coverage)

| Curve | AURC (lower is better) | Risk at 80% coverage | Risk at 50% coverage |
|---|---|---|---|
| A  ED2D, score-margin threshold | 0.263 | 28.1% | 25.0% |
| D  V-MAD, plain confidence threshold | 0.128 | 18.8% | 15.0% |
| D  V-MAD, evidence-aware abstention | 0.180 | 25.0% | 30.0% |

![risk vs coverage](risk_coverage.png)

## Reliability (V-MAD)

- Evidence snippets per claim: 9.6 from 7.3 distinct domains; fact-check pages blocked per claim: 2.5
- Share of atomic facts settled by evidence (decisive): 65.0%
- Debater assertions not supported by evidence (unsupported-claim rate): 49.2%
- Abstention rate (E): 45.0%
- Web-search failures per claim: 0.07

## Caveats

- n = 40: confidence intervals are wide; treat as a feasibility result.
- Web search is not restricted to pages published before each claim; later news coverage of the debunk may leak in despite the fact-check-site block list.
- A uses the public D2D repo with simplified prompts and Qwen2.5-14B, not the paper's GPT-4o setup.
- V-MAD here is a lean single-round version (~6 LLM calls); the full design has more rounds.