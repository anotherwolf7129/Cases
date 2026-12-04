"""Download the raw data the forecaster needs.

Sources
  Supreme Court Database (SCDB), Modern release 2026-01, terms 1946 to 2025.
    https://scdb.la.psu.edu/data/2026-release-01/
  Oyez public API, cases for the term being forecast.
    https://api.oyez.org/cases

Run from the repo root: python scripts/fetch_data.py [--term 2026]
Only the Python standard library is used so it runs anywhere, including CI.
"""

import argparse
import io
import json
import pathlib
import time
import urllib.request
import zipfile

RAW = pathlib.Path("data/raw")

SCDB_RELEASE = "2026_01"
SCDB_FILES = {
    # case centered, organized by docket
    f"SCDB_{SCDB_RELEASE}_caseCentered_Docket.csv": "https://scdb.la.psu.edu/?jet_download=1b908bd1a2af99429c8075f022a612c40c2eaafd",
    # justice centered, organized by docket
    f"SCDB_{SCDB_RELEASE}_justiceCentered_Docket.csv": "https://scdb.la.psu.edu/?jet_download=4db4f5ee0592297ad04cecf326c3f98a49b9bca7",
}

UA = {"User-Agent": "Mozilla/5.0 (cases-forecaster research project)"}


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


def save_scdb():
    for name, url in SCDB_FILES.items():
        body = get(url)
        # the site may serve either a bare CSV or a zip holding one
        if body[:2] == b"PK":
            with zipfile.ZipFile(io.BytesIO(body)) as z:
                inner = [n for n in z.namelist() if n.lower().endswith(".csv")][0]
                body = z.read(inner)
        (RAW / name).write_bytes(body)
        print(f"saved {name} ({len(body):,} bytes)")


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
        time.sleep(0.3)
    print(f"saved {len(listing)} Oyez cases for term {term}")


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--term", type=int, default=2026)
    args = ap.parse_args()
    RAW.mkdir(parents=True, exist_ok=True)
    save_scdb()
    save_oyez(args.term)
