"""Compute oral argument features for decided and pending cases.

Usage (from the repo root):
  python scripts/build_argument_features.py DIR [DIR ...]

Each DIR holds Oyez case files named <term>.<docket>.json with transcripts
<term>.<docket>-t01.json (the layout of github.com/walkerdb/supreme_court_transcripts),
or <docket>.json files with an "_transcripts" list (the layout written by
scripts/fetch_data.py). Writes data/argument_features.csv.
"""

import csv
import json
import pathlib
import sys

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[1]))

from cases.argument import argument_features, summarize, us_amicus  # noqa: E402

OUT = pathlib.Path("data/argument_features.csv")


def rows_from_dir(d):
    d = pathlib.Path(d)
    for f in sorted(d.glob("*.json")):
        if f.name.startswith("_") or "-t0" in f.name or "-t1" in f.name:
            continue
        detail = json.loads(f.read_text())
        if not isinstance(detail, dict) or "docket_number" not in detail:
            continue
        trans = detail.pop("_transcripts", None)
        if trans is None:
            trans = [json.loads(t.read_text()) for t in sorted(d.glob(f.stem + "-t*.json"))]
        tot, per_j = argument_features(detail, trans)
        base = dict(term=detail.get("term"), docket=(detail.get("docket_number") or "").strip(),
                    name=detail.get("name"), us_amicus=us_amicus(detail))
        if tot is None:
            # no transcript yet: keep the amicus line-up, which Oyez lists in advance
            if detail.get("advocates"):
                yield dict(base, _partial=True)
            continue
        s = summarize(tot, per_j)
        yield dict(base, **tot, **{k: round(v, 4) for k, v in s.items()})


def main():
    rows = {}
    if OUT.exists():
        for r in csv.DictReader(OUT.open()):
            rows[(r["term"], r["docket"])] = r
    for d in sys.argv[1:]:
        for r in rows_from_dir(d):
            k = (str(r["term"]), r["docket"])
            if r.pop("_partial", False) and rows.get(k, {}).get("arg_word_diff") not in (None, ""):
                continue  # never replace transcript counts with a partial row
            rows[k] = r
    fields = ["term", "docket", "name", "pet_turns", "resp_turns", "pet_words", "resp_words",
              "pet_seconds", "resp_seconds",
              "arg_turn_diff", "arg_word_diff", "arg_justices_tilt", "us_amicus"]
    with OUT.open("w", newline="") as fh:
        w = csv.DictWriter(fh, fieldnames=fields)
        w.writeheader()
        for k in sorted(rows):
            w.writerow({f: rows[k].get(f) for f in fields})
    print(f"wrote {len(rows)} cases to {OUT}")


if __name__ == "__main__":
    main()
