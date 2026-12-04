# Backtest

Each term is predicted by a model trained only on earlier terms.
Accuracy is the share of cases where the predicted winner (petitioner or respondent) was right.

| Terms | Cases | Model | Always petitioner | Null (last 10 terms) | Brier |
|---|---|---|---|---|---|
| 1970-2025 | 6300 | 64.4% | 63.9% | 63.9% | 0.223 |
| 1970-1999 | 4301 | 63.3% | 62.1% | 62.1% | 0.226 |
| 2000-2025 | 1999 | 66.7% | 67.7% | 67.7% | 0.219 |
| 2016-2025 | 687 | 69.0% | 68.6% | 68.6% | 0.218 |
