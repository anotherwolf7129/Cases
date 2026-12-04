"""Forecast pending cases and write dated predictions with reasons.

Input:  data/pending/OT<term>.csv, cases hand-coded in the SCDB scheme from
        pre-decision sources (see data/pending/README.md).
Output: predictions/OT<term>.json and predictions/OT<term>.md

A prediction file is never overwritten for a case that already has a
prediction, so the git history is a timestamped record of what was forecast
before each decision. Pass --refresh to re-forecast cases with no decision yet.

Run from the repo root: python scripts/predict.py [--term 2026]
"""

import argparse
import datetime as dt
import json
import pathlib
import subprocess
import sys

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[1]))

import pandas as pd  # noqa: E402

from cases import codebook as cb  # noqa: E402
from cases.data import load_all  # noqa: E402
from cases.explain import confidence_label, reasons, similar_cases, similar_summary  # noqa: E402
from cases.features import attach_arguments, build, build_pending  # noqa: E402
from cases.model import contributions, fit, predict  # noqa: E402

PRED = pathlib.Path("predictions")


def git_rev():
    try:
        return subprocess.check_output(["git", "rev-parse", "--short", "HEAD"], text=True).strip()
    except Exception:  # noqa: BLE001
        return "unknown"


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--term", type=int, default=2026)
    ap.add_argument("--refresh", action="store_true")
    args = ap.parse_args()
    term = args.term

    cases, votes = load_all()
    X, hist = build(cases, votes)
    model = fit(X[X["term"] < term])

    pending = pd.read_csv(f"data/pending/OT{term}.csv", comment="#", dtype={"docket": str})
    pending["term"] = term
    pending = attach_arguments(pending, "data/argument_features.csv")
    last_term = votes["term"].max()
    bench = list(votes[votes["term"] == last_term]["justiceName"].unique())
    P = build_pending(pending, hist, term, bench)
    probs = predict(model, P)
    contrib = contributions(model, P)

    out_json = PRED / f"OT{term}.json"
    existing = json.loads(out_json.read_text()) if out_json.exists() else {"cases": {}}
    now = dt.datetime.now(dt.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")

    cal = pd.read_csv("results/calibration.csv") if pathlib.Path("results/calibration.csv").exists() \
        else None

    def hit_rate(p):
        if cal is None:
            return None
        strength = abs(p - 0.5) * 2
        for _, r in cal.iterrows():
            if r["lo"] <= strength <= r["hi"]:
                return dict(rate=round(float(r["hit_rate"]), 3), n=int(r["n"]))
        return None

    for i, idx in enumerate(P.index):
        rec = pending.loc[idx]
        key = rec["docket"].strip()
        if key in existing["cases"] and not args.refresh:
            continue
        if key in existing["cases"] and existing["cases"][key].get("outcome"):
            continue
        p = float(probs[i])
        row = P.loc[idx]
        sim = similar_cases(cases, row)
        existing["cases"][key] = dict(
            docket=key, name=rec["name"], predicted_at=now,
            predicted_winner="petitioner" if p >= 0.5 else "respondent",
            p_petitioner=round(p, 3), confidence=confidence_label(p), backtest=hit_rate(p),
            petitioner=rec["petitioner_name"], respondent=rec["respondent_name"],
            from_court=cb.source_group(rec["caseSource"]),
            ruling_below=cb.LC_DISPOSITION.get(int(rec["lcDisposition"]), ""),
            issue=cb.issue_label(rec["issue"]),
            argued=bool(pd.notna(row.get("arg_word_diff"))),
            reasons=reasons(contrib.loc[idx], row),
            similar=sim, similar_summary=similar_summary(sim),
            coding_notes=rec.get("notes", ""),
        )
    existing.update(term=term, model_trained_through=int(X["term"].max()),
                    bench=bench, code_version=git_rev())
    PRED.mkdir(exist_ok=True)
    out_json.write_text(json.dumps(existing, indent=1, default=str))
    write_markdown(existing, PRED / f"OT{term}.md")
    print(f"wrote {out_json} with {len(existing['cases'])} cases")


def write_markdown(data, path):
    L = [f"# October Term {data['term']} forecasts", "",
         "Each forecast was made before the decision and is kept in git history, so the "
         "commit date proves when it was made. \"p\" is the model's probability that the "
         "petitioner wins (the Court reverses or vacates).", "",
         "| Case | Docket | Forecast | p(petitioner) | Backtest hit rate | Outcome |",
         "|---|---|---|---|---|---|"]
    items = sorted(data["cases"].values(), key=lambda c: -abs(c["p_petitioner"] - 0.5))
    for c in items:
        oc = c.get("outcome", "pending")
        mark = "" if oc == "pending" else (" ✓" if oc == c["predicted_winner"] else " ✗")
        L.append(f"| {c['name']} | {c['docket']} | {c['predicted_winner']} | "
                 f"{c['p_petitioner']:.2f} | "
                 f"{(str(round(100 * c['backtest']['rate'])) + '%') if c.get('backtest') else ''} | "
                 f"{oc}{mark} |")
    L.append("")
    for c in items:
        L += [f"## {c['name']} ({c['docket']})", "",
              f"**Forecast: {c['predicted_winner']} wins** "
              f"(p(petitioner) = {c['p_petitioner']:.2f}, {c['confidence']} confidence). "
              f"Made {c['predicted_at']}.", "",
              *([f"In the 2000 to 2025 backtest, forecasts this strong were right "
                 f"{c['backtest']['rate']:.0%} of the time ({c['backtest']['n']} cases).", ""]
                if c.get("backtest") else []),
              *(["No argument transcript was available yet, so this forecast does not use "
                 "the oral argument signals.", ""] if not c.get("argued", True) else []),
              f"From the {c['from_court']}, which {c['ruling_below']}. Issue: {c['issue']}.", "",
              "**Why**", ""]
        for r in c["reasons"]:
            L.append(f"- Favors the {r['favors']}: {r['text']}")
        L += ["", "**Closest decided cases**", ""]
        for s in c["similar"]:
            cite = f", {s['cite']}" if s["cite"] else ""
            L.append(f"- [{s['name']}]({s['link']}) ({s['term']}{cite}): "
                     f"{s['winner']} won {s['votes']}")
        if c.get("similar_summary"):
            L += ["", c["similar_summary"]]
        L.append("")
    path.write_text("\n".join(L))


if __name__ == "__main__":
    main()
