"""Download the Oyez data for the term being forecast.

The Supreme Court Database (SCDB) is not fetched here. Its site blocks automated
downloads, so the two SCDB CSV files are downloaded by hand from
https://scdb.la.psu.edu/data/2026-release-01/ and committed to data/raw/
(see data/README.md).

Oyez public API, cases for the term being forecast: https://api.oyez.org/cases

Run from the repo root: python scripts/fetch_data.py [--term 2026]
Only the Python standard library is used so it runs anywhere, including CI.
"""

import argparse
import json
import pathlib
import time
import urllib.request

RAW = pathlib.Path("data/raw")
UA = {"User-Agent": "cases-forecaster (https://github.com/anotherwolf7129/Cases)"}


def get(url, tries=4):
    for i in range(tries):
        try:
            req = urllib.request.Request(url, headers=UA)
            with urllib.request.urlopen(req, timeout=60) as r:
                return r.read()
        except Exception as e:  # noqa: BLE001
            if i == tries - 1:
                raise
            print(f"retry {url}: {e}")
            time.sleep(3 * (i + 1))


def save_oyez(term):
    out = RAW / f"oyez_{term}"
    out.mkdir(parents=True, exist_ok=True)
    listing = json.loads(get(f"https://api.oyez.org/cases?per_page=0&filter=term:{term}"))
    (out / "_cases.json").write_text(json.dumps(listing, indent=1))
    for c in listing:
        href = c.get("href")
        if not href:
            continue
        detail = json.loads(get(href))
        docket = c.get("docket_number", "unknown").replace(" ", "_")
        (out / f"{docket}.json").write_text(json.dumps(detail, indent=1))
        time.sleep(0.5)
    print(f"saved {len(listing)} Oyez cases for term {term}")


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--term", type=int, default=2026)
    args = ap.parse_args()
    RAW.mkdir(parents=True, exist_ok=True)
    save_oyez(args.term)
