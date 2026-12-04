"""Locate and load the raw SCDB files."""

import pathlib

from .features import load_cases, load_votes

RAW = pathlib.Path(__file__).resolve().parents[1] / "data" / "raw"


def _find(kind):
    hits = sorted(RAW.glob(f"SCDB_*_{kind}Centered_Docket.csv*"))
    if not hits:
        raise SystemExit(
            f"Missing SCDB {kind}-centered docket CSV in {RAW}. "
            "Download it from https://scdb.la.psu.edu/data/ (see data/README.md).")
    return hits[-1]


def load_all():
    arg = RAW.parent / "argument_features.csv"
    return load_cases(_find("case"), arg), load_votes(_find("justice"))
