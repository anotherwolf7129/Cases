"""Build pre-decision features from the Supreme Court Database.

Every feature is something a forecaster could know before the Court rules:
who the parties are, which court the case came from, what that court did,
what the case is about, and how the sitting justices have voted in earlier
terms. Every rate is computed only from terms before the case's own term, so
no feature uses the outcome it is trying to predict.

Known limits (also stated in the README): SCDB codes `issue`, `issueArea` and
`lcDispositionDirection` after reading the Court's opinion. For pending cases
we code them from the questions presented and the lower court ruling, which is
what a forecaster sees, but the historical codes may carry a little hindsight.
"""

import numpy as np
import pandas as pd

from . import codebook as cb

# decisionType: 1 opinion of the court, 6 orally argued per curiam, 7 judgment of the court
KEEP_DECISION_TYPES = {1, 6, 7}

CATEGORICAL = [
    "pet_group", "resp_group", "source_grp", "lc_disp", "lc_dir", "issue_area", "jurisdiction",
]
NUMERIC = [
    "term", "source_pet_rate", "issue_pet_rate", "petgroup_pet_rate", "court_pet_rate",
    "bench_median_lib", "bench_vs_lower", "bench_area_vs_lower", "bench_pet_rate",
    "us_party", "arg_turn_diff", "arg_word_diff", "arg_justices_tilt", "us_amicus",
]
ARGUMENT = ["arg_turn_diff", "arg_word_diff", "arg_justices_tilt", "us_amicus"]
FEATURES = CATEGORICAL + NUMERIC

SMOOTH = 10  # pseudo-count for smoothed rates
WINDOW = 10  # terms of history used for court-level rates
JUSTICE_WINDOW = 6  # terms of history used for each justice


def attach_arguments(df, path):
    """Add oral argument features, matched on term and docket number."""
    try:
        a = pd.read_csv(path, dtype={"docket": str, "term": str})
    except FileNotFoundError:
        return df
    a["key"] = a["term"].str.strip() + "|" + a["docket"].str.strip()
    a = a.drop_duplicates("key").set_index("key")
    key = df["term"].astype(int).astype(str) + "|" + df["docket"].astype(str).str.strip()
    for col in ARGUMENT:
        df[col] = key.map(a[col]).values
    return df


def load_cases(path, argument_path=None):
    df = pd.read_csv(path, encoding="latin-1", low_memory=False)
    df = df[df["decisionType"].isin(KEEP_DECISION_TYPES)]
    df = df[df["partyWinning"].isin([0, 1])].copy()
    df["y"] = df["partyWinning"].astype(int)
    if argument_path is not None:
        df = attach_arguments(df, argument_path)
    return df


def load_votes(path):
    v = pd.read_csv(path, encoding="latin-1", low_memory=False)
    v = v[v["decisionType"].isin(KEEP_DECISION_TYPES)].copy()
    # a justice "votes for the petitioner" when in the majority of a petitioner win,
    # or in dissent from a petitioner loss
    maj = v["majority"] == 2
    dis = v["majority"] == 1
    pw = v["partyWinning"]
    v["pet_vote"] = np.where((maj & (pw == 1)) | (dis & (pw == 0)), 1.0,
                             np.where((maj & (pw == 0)) | (dis & (pw == 1)), 0.0, np.nan))
    v["lib_vote"] = v["direction"].map({2: 1.0, 1: 0.0})
    return v


def _rate(wins, n, prior):
    return (wins + SMOOTH * prior) / (n + SMOOTH)


def _base_columns(df):
    out = pd.DataFrame(index=df.index)
    out["term"] = df["term"].astype(int)
    out["pet_group"] = df["petitioner"].map(cb.party_group)
    out["resp_group"] = df["respondent"].map(cb.party_group)
    out["source_grp"] = df["caseSource"].map(cb.source_group)
    out["lc_disp"] = df["lcDisposition"].fillna(-1).astype(int).astype(str)
    out["lc_dir"] = df["lcDispositionDirection"].fillna(3).astype(int).astype(str)
    out["issue_area"] = df["issueArea"].fillna(-1).astype(int).astype(str)
    out["jurisdiction"] = df["jurisdiction"].fillna(-1).astype(int).astype(str)
    out["issue"] = df["issue"].fillna(-1).astype(int)
    pet_us = out["pet_group"] == "federal government"
    resp_us = out["resp_group"] == "federal government"
    out["us_party"] = np.select([pet_us, resp_us], [1, -1], 0)
    for col in ARGUMENT:  # oral argument counts, missing before 2000 or before argument
        out[col] = pd.to_numeric(df[col], errors="coerce") if col in df else np.nan
    return out


class History:
    """Rates computed from decided cases in earlier terms."""

    def __init__(self, cases, votes):
        self.cases = _base_columns(cases).assign(y=cases["y"].values)
        self.votes = votes

    def court_rates(self, term, rows):
        """Smoothed petitioner win rates for the given rows, using terms before `term`."""
        past = self.cases[(self.cases["term"] < term) & (self.cases["term"] >= term - WINDOW)]
        prior = past["y"].mean() if len(past) else 0.6
        out = pd.DataFrame(index=rows.index)
        out["court_pet_rate"] = _rate(
            past[past["term"] >= term - 3]["y"].sum(), (past["term"] >= term - 3).sum(), prior)
        for key, col in [("source_grp", "source_pet_rate"), ("pet_group", "petgroup_pet_rate")]:
            g = past.groupby(key)["y"].agg(["sum", "count"])
            s = rows[key].map(g["sum"]).fillna(0)
            n = rows[key].map(g["count"]).fillna(0)
            out[col] = _rate(s, n, prior)
        # issue uses all earlier terms since 1946, because single issues are rare
        allpast = self.cases[self.cases["term"] < term]
        g = allpast.groupby("issue")["y"].agg(["sum", "count"])
        s = rows["issue"].map(g["sum"]).fillna(0)
        n = rows["issue"].map(g["count"]).fillna(0)
        out["issue_pet_rate"] = _rate(s, n, prior)
        out["_issue_n"] = n
        return out

    def justice_profile(self, term, justices):
        """Each justice's liberal vote share and petitioner vote share in recent earlier terms."""
        v = self.votes[(self.votes["term"] < term) & (self.votes["term"] >= term - JUSTICE_WINDOW)]
        v = v[v["justiceName"].isin(justices)]
        prof = v.groupby("justiceName").agg(lib=("lib_vote", "mean"), pet=("pet_vote", "mean"),
                                            n=("lib_vote", "count"))
        by_area = v.groupby(["justiceName", "issueArea"])["lib_vote"].agg(["mean", "count"])
        return prof, by_area

    def bench_features(self, term, rows, justices):
        prof, by_area = self.justice_profile(term, justices)
        out = pd.DataFrame(index=rows.index)
        if len(prof) == 0:
            out["bench_median_lib"] = 0.5
            out["bench_pet_rate"] = 0.6
            out["bench_vs_lower"] = 0.0
            out["bench_area_vs_lower"] = 0.0
            return out
        med = float(np.median(prof["lib"].dropna())) if prof["lib"].notna().any() else 0.5
        out["bench_median_lib"] = med
        out["bench_pet_rate"] = float(prof["pet"].mean())
        # median justice's liberal share within each issue area, shrunk toward overall
        area_med = {}
        for area in rows["issue_area"].unique():
            vals = []
            for j in prof.index:
                if (j, float(area)) in by_area.index:
                    m, c = by_area.loc[(j, float(area))]
                    vals.append((m * c + SMOOTH * prof.loc[j, "lib"]) / (c + SMOOTH))
                else:
                    vals.append(prof.loc[j, "lib"])
            vals = [x for x in vals if pd.notna(x)]
            area_med[area] = float(np.median(vals)) if vals else med
        area_lib = rows["issue_area"].map(area_med)
        # positive: the bench leans the same way the lower court ruled (favors affirming)
        sign = rows["lc_dir"].map({"2": 1.0, "1": -1.0}).fillna(0.0)
        out["bench_vs_lower"] = sign * (med - 0.5)
        out["bench_area_vs_lower"] = sign * (area_lib - 0.5)
        return out


def build(cases, votes, terms=None):
    """Feature table for decided cases, one term at a time, using only earlier terms."""
    base = _base_columns(cases)
    hist = History(cases, votes)
    benches = votes.groupby(["term"])["justiceName"].unique()
    parts = []
    for term in sorted(base["term"].unique()):
        if terms is not None and term not in terms:
            continue
        rows = base[base["term"] == term]
        bench = list(benches.get(term, []))
        f = pd.concat([rows, hist.court_rates(term, rows), hist.bench_features(term, rows, bench)],
                      axis=1)
        parts.append(f)
    X = pd.concat(parts)
    X["y"] = cases.loc[X.index, "y"]
    return X, hist


def build_pending(pending, hist, term, justices):
    """Feature table for undecided cases coded in the SCDB scheme."""
    rows = _base_columns(pending)
    return pd.concat([rows, hist.court_rates(term, rows), hist.bench_features(term, rows, justices)],
                     axis=1)


def to_model_frame(X):
    M = X[FEATURES].copy()
    for c in CATEGORICAL:
        M[c] = M[c].astype("category")
    return M
