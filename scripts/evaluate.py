"""Backtest: predict every term from 1970 on using only earlier terms.

Writes results/backtest_by_term.csv and results/backtest.md.
Run from the repo root: python scripts/evaluate.py
"""

import pathlib
import sys

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[1]))

import pandas as pd  # noqa: E402

from cases.data import load_all  # noqa: E402
from cases.features import build  # noqa: E402
from cases.model import rolling_eval  # noqa: E402

OUT = pathlib.Path("results")


def summarize(df, lo, hi):
    d = df[(df["term"] >= lo) & (df["term"] <= hi)]
    w = d["n"]
    return dict(
        period=f"{lo}-{hi}", cases=int(w.sum()),
        model=(d["model_acc"] * w).sum() / w.sum(),
        always_petitioner=(d["always_petitioner_acc"] * w).sum() / w.sum(),
        null_last10=(d["null10_acc"] * w).sum() / w.sum(),
        brier=(d["brier"] * w).sum() / w.sum(),
    )


def main():
    cases, votes = load_all()
    X, _ = build(cases, votes)
    by_term, preds = rolling_eval(X, first_test=1970)
    OUT.mkdir(exist_ok=True)
    by_term.to_csv(OUT / "backtest_by_term.csv", index=False)
    rows = [summarize(by_term, a, b) for a, b in [(1970, 2025), (1970, 1999), (2000, 2025),
                                                 (2016, 2025)]]
    s = pd.DataFrame(rows)
    lines = ["# Backtest", "",
             "Each term is predicted by a model trained only on earlier terms.",
             "Accuracy is the share of cases where the predicted winner (petitioner or respondent) "
             "was right.", "",
             "| Terms | Cases | Model | Always petitioner | Null (last 10 terms) | Brier |",
             "|---|---|---|---|---|---|"]
    for r in rows:
        lines.append(f"| {r['period']} | {r['cases']} | {r['model']:.1%} | "
                     f"{r['always_petitioner']:.1%} | {r['null_last10']:.1%} | {r['brier']:.3f} |")
    (OUT / "backtest.md").write_text("\n".join(lines) + "\n")
    print(s.to_string(index=False))


if __name__ == "__main__":
    main()
