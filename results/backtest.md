# Backtest

Each term is predicted by a model trained only on earlier terms.
Accuracy is the share of cases where the predicted winner (petitioner or respondent) was right.

| Terms | Cases | Model | Always petitioner | Null (last 10 terms) | Brier |
|---|---|---|---|---|---|
| 1970-2025 | 6300 | 65.2% | 63.9% | 63.9% | 0.218 |
| 1970-1999 | 4301 | 64.1% | 62.1% | 62.1% | 0.221 |
| 2000-2025 | 1999 | 67.6% | 67.7% | 67.7% | 0.210 |
| 2016-2025 | 687 | 69.4% | 68.6% | 68.6% | 0.207 |

## Beyond accuracy

The Court reverses about two thirds of the cases it hears, so always picking the petitioner is a strong baseline. The model's value is in its probabilities: a lower Brier score than the base rate means its probabilities are more informative, and AUC measures how well it ranks likely reversals above likely affirmances (0.5 is chance).

| Terms | AUC | Brier (model) | Brier (base rate) | Respondent picks right | Confident picks right |
|---|---|---|---|---|---|
| 2000-2025 | 0.623 | 0.210 | 0.221 | 49% of 235 | 82% of 279 |
| 2016-2025 | 0.615 | 0.207 | 0.217 | 55% of 66 | 82% of 74 |

Confident picks are forecasts with p(petitioner) of at least 0.80 or at most 0.35.
