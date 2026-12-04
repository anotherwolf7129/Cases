"""Record outcomes for forecast cases once the Court decides them, and report the score.

Reads decisions from the Oyez data in data/raw/oyez_<term>/ and fills in the
"outcome" field of predictions/OT<term>.json. Forecasts themselves are never
changed. Standard library only so it can run in CI after each data fetch.

Run from the repo root: python scripts/score.py [--term 2026]
"""

import argparse
import json
import pathlib
import re


def norm(s):
    return re.sub(r"[^a-z0-9]", "", (s or "").lower())


def winner_side(detail):
    decs = detail.get("decisions") or []
    if not decs:
        return None
    wp = norm(decs[0].get("winning_party"))
    if not wp:
        return None
    first, second = norm(detail.get("first_party")), norm(detail.get("second_party"))
    if first and (wp in first or first in wp):
        return "petitioner"
    if second and (wp in second or second in wp):
        return "respondent"
    return None


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--term", type=int, default=2026)
    args = ap.parse_args()
    pred_path = pathlib.Path(f"predictions/OT{args.term}.json")
    if not pred_path.exists():
        print("no predictions yet")
        return
    data = json.loads(pred_path.read_text())
    raw = pathlib.Path(f"data/raw/oyez_{args.term}")
    changed = 0
    for key, c in data["cases"].items():
        if c.get("outcome"):
            continue
        f = raw / f"{key.replace(' ', '_')}.json"
        if not f.exists():
            continue
        side = winner_side(json.loads(f.read_text()))
        if side:
            c["outcome"] = side
            changed += 1
    done = [c for c in data["cases"].values() if c.get("outcome")]
    right = sum(c["outcome"] == c["predicted_winner"] for c in done)
    data["score"] = dict(decided=len(done), correct=right,
                         accuracy=round(right / len(done), 3) if done else None)
    pred_path.write_text(json.dumps(data, indent=1))
    print(f"updated {changed}; score {right}/{len(done)}")


if __name__ == "__main__":
    main()
