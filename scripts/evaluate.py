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
    # extra diagnostics for the era with argument transcripts
    from sklearn.metrics import roc_auc_score
    d = X.loc[preds.dropna().index].assign(p=preds.dropna())
    extra = []
    for lo, hi in [(2000, 2025), (2016, 2025)]:
        e = d[(d["term"] >= lo) & (d["term"] <= hi)]
        base_p = e["term"].map(lambda t: X[(X["term"] < t) & (X["term"] >= t - 10)]["y"].mean())
        resp = e[e["p"] < 0.5]
        conf = e[(e["p"] >= 0.8) | (e["p"] <= 0.35)]
        extra.append(dict(
            period=f"{lo}-{hi}", auc=roc_auc_score(e["y"], e["p"]),
            brier=((e["p"] - e["y"]) ** 2).mean(), brier_base=((base_p - e["y"]) ** 2).mean(),
            n_resp=len(resp), resp_right=(resp["y"] == 0).mean() if len(resp) else float("nan"),
            n_conf=len(conf), conf_right=((conf["p"] >= 0.5) == conf["y"]).mean(),
        ))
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
    lines += ["", "## Beyond accuracy", "",
              "The Court reverses about two thirds of the cases it hears, so always picking the "
              "petitioner is a strong baseline. The model's value is in its probabilities: a lower "
              "Brier score than the base rate means its probabilities are more informative, and "
              "AUC measures how well it ranks likely reversals above likely affirmances "
              "(0.5 is chance).", "",
              "| Terms | AUC | Brier (model) | Brier (base rate) | Respondent picks right | "
              "Confident picks right |", "|---|---|---|---|---|---|"]
    for r in extra:
        lines.append(f"| {r['period']} | {r['auc']:.3f} | {r['brier']:.3f} | {r['brier_base']:.3f} | "
                     f"{r['resp_right']:.0%} of {r['n_resp']} | {r['conf_right']:.0%} of {r['n_conf']} |")
    lines += ["", "Confident picks are forecasts with p(petitioner) of at least 0.80 or at most 0.35."]
    (OUT / "backtest.md").write_text("\n".join(lines) + "\n")
    print(pd.DataFrame(extra).to_string(index=False))
    # how often forecasts of a given strength were right, 2000 onward (used to label forecasts)
    e = d[d["term"] >= 2000].copy()
    e["strength"] = (e["p"] - 0.5).abs() * 2
    bins = [0, 0.1, 0.2, 0.3, 0.4, 0.5, 1.0]
    e["bin"] = pd.cut(e["strength"], bins, include_lowest=True)
    cal = e.groupby("bin", observed=True).apply(
        lambda g: pd.Series(dict(n=len(g), hit_rate=((g["p"] >= 0.5) == g["y"]).mean())))
    cal.insert(0, "lo", bins[:-1][:len(cal)])
    cal.insert(1, "hi", bins[1:][:len(cal)])
    cal.to_csv(OUT / "calibration.csv", index=False)
    print(cal)
    print(s.to_string(index=False))


if __name__ == "__main__":
    main()
