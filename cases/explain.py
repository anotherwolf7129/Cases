"""Turn a prediction into reasons a person can check.

Two kinds of reasons:
1. Which pre-decision factors pushed the forecast toward the petitioner or the
   respondent, measured with TreeSHAP contributions, and stated with the real
   historical numbers behind each factor.
2. The most similar cases the Court already decided, with their outcomes and
   links to the opinions, so the reader can see the precedent the pattern rests on.
"""

import re

import numpy as np
import pandas as pd

from . import codebook as cb
from .features import JUSTICE_WINDOW, WINDOW


def _pct(x):
    return f"{100 * x:.0f}%"


def _a(group):
    if group in ("federal government",):
        return "the " + group
    return ("an " if group[0] in "aeiou" else "a ") + group


def nice_name(name):
    n = str(name).title().replace(" V. ", " v. ")
    return re.sub(r"\b(Llc|Inc|Ii|Iii|U\.S\.)\b", lambda m: m.group(0).upper()
                  if m.group(0) in ("Ii", "Iii") else m.group(0).replace("Llc", "LLC"), n)


def factor_sentence(feat, row, stats):
    t = int(row["term"])
    if feat == "source_pet_rate":
        return (f"Cases from the {row['source_grp']}: petitioners won "
                f"{_pct(row['source_pet_rate'])} of them in the {WINDOW} terms before {t} "
                f"(smoothed rate).")
    if feat == "issue_pet_rate":
        n = int(row.get("_issue_n", 0))
        return (f"Issue \"{cb.issue_label(row['issue'])}\": petitioners won "
                f"{_pct(row['issue_pet_rate'])} of {n} earlier decided cases on it (smoothed).")
    if feat == "petgroup_pet_rate":
        return (f"Petitioner type ({row['pet_group']}): such petitioners won "
                f"{_pct(row['petgroup_pet_rate'])} in the {WINDOW} terms before {t}.")
    if feat == "court_pet_rate":
        return (f"Baseline: the Court sided with petitioners in {_pct(row['court_pet_rate'])} "
                f"of cases over the last three terms.")
    if feat in ("bench_vs_lower", "bench_area_vs_lower"):
        lc = {"1": "conservative", "2": "liberal"}.get(str(row["lc_dir"]), "unclassified")
        lean = "liberal" if row["bench_median_lib"] > 0.5 else "conservative"
        area = cb.ISSUE_AREA.get(int(float(row["issue_area"])), "this area")
        scope = f"in {area} cases" if feat == "bench_area_vs_lower" else "overall"
        agree = "fits" if row[feat] > 0 else "cuts against"
        return (f"The lower court ruled in a {lc} direction (SCDB coding). The median justice of "
                f"this bench voted liberal {_pct(row['bench_median_lib'])} of the time over the "
                f"previous {JUSTICE_WINDOW} terms, a {lean} lean that {agree} the ruling below "
                f"({scope}).")
    if feat == "bench_median_lib":
        return (f"Bench ideology: the median justice voted liberal in "
                f"{_pct(row['bench_median_lib'])} of cases over the previous {JUSTICE_WINDOW} terms.")
    if feat == "bench_pet_rate":
        return (f"These justices voted for the petitioner {_pct(row['bench_pet_rate'])} of the time "
                f"over the previous {JUSTICE_WINDOW} terms.")
    if feat == "us_party":
        side = {1: "petitioner", -1: "respondent"}.get(int(row["us_party"]))
        return (f"The federal government is the {side}." if side
                else "The federal government is not a party.")
    if feat == "pet_group":
        return f"The petitioner is {_a(row['pet_group'])}."
    if feat == "resp_group":
        return f"The respondent is {_a(row['resp_group'])}."
    if feat == "source_grp":
        return f"The case comes from the {row['source_grp']}."
    if feat == "lc_disp":
        return f"The court below {cb.LC_DISPOSITION.get(int(row['lc_disp']), 'ruled')}."
    if feat == "lc_dir":
        lc = {"1": "conservative", "2": "liberal"}.get(str(row["lc_dir"]), "unclassified")
        return f"The ruling below is coded {lc} in direction."
    if feat == "issue_area":
        return f"Issue area: {cb.ISSUE_AREA.get(int(float(row['issue_area'])), 'other')}."
    if feat == "jurisdiction":
        return "The case came by writ of certiorari." if str(row["jurisdiction"]) == "1" \
            else "The case came by a route other than certiorari."
    if feat == "us_amicus":
        u = row.get("us_amicus")
        if pd.isna(u) or int(u) == 0:
            return "The United States did not argue as a friend of the court (amicus) for either side."
        side = "petitioner" if int(u) > 0 else "respondent"
        return (f"The United States argued as amicus supporting the {side}. Since 2000, the side "
                f"the Solicitor General supports has usually won.")
    if feat in ("arg_word_diff", "arg_turn_diff", "arg_justices_tilt"):
        if pd.isna(row.get(feat)):
            return "No oral argument transcript yet."
        wd = row["arg_word_diff"]
        more = "respondent's" if wd > 0 else "petitioner's"
        share = 50 * (1 + abs(wd))
        if feat == "arg_justices_tilt":
            n = int(abs(row["arg_justices_tilt"]))
            if n == 0:
                return ("At oral argument, as many justices aimed their questions mostly at one side "
                        "as at the other.")
            side = "respondent" if row["arg_justices_tilt"] > 0 else "petitioner"
            who = "justice" if n == 1 else "justices"
            return (f"At oral argument, on net {n} {who} aimed more of their questioning "
                    f"(per minute) at the {side}'s side. The side questioned more usually loses.")
        if feat == "arg_turn_diff":
            td = row["arg_turn_diff"]
            side = "respondent" if td > 0 else "petitioner"
            return (f"At oral argument, the justices interrupted or questioned the {side}'s side "
                    f"more often ({50 * (1 + abs(td)):.0f}% of justice turns). The side questioned "
                    f"more usually loses.")
        return (f"At oral argument, {share:.0f}% of the justices' words came during the {more} "
                f"time at the lectern. The side the justices talk at more usually loses.")
    if feat == "term":
        return (f"The long-run baseline: how often petitioners have won in the decades before "
                f"the {t} term.")
    return feat


def reasons(contrib_row, row, top=5):
    c = contrib_row.drop("_base")
    order = c.abs().sort_values(ascending=False).index[:top]
    out = []
    for f in order:
        out.append(dict(
            factor=f,
            favors="petitioner" if c[f] > 0 else "respondent",
            weight=round(float(c[f]), 3),
            text=factor_sentence(f, row, None),
        ))
    return out


def courtlistener_link(cite, name):
    if isinstance(cite, str) and "U.S." in cite:
        vol, _, page = cite.partition(" U.S. ")
        if vol.strip().isdigit() and page.strip().isdigit():
            return f"https://www.courtlistener.com/c/U.S./{vol.strip()}/{page.strip()}/"
    from urllib.parse import quote
    return f"https://www.courtlistener.com/?q={quote(str(name))}&type=o&court=scotus"


def similar_cases(cases, row, k=5, since=1990):
    """Decided cases on the same issue, ranked by how closely they match."""
    term = int(row["term"])
    pool = cases[(cases["term"] < term) & (cases["term"] >= since)].copy()
    same_issue = pool[pool["issue"] == row["issue"]]
    if len(same_issue) < k:
        same_issue = pool[pool["issueArea"].astype(str).str.split(".").str[0]
                          == str(row["issue_area"]).split(".")[0]]
    s = same_issue.copy()
    score = (s["issue"] == row["issue"]).astype(float) * 3
    score += (s["caseSource"].map(cb.source_group) == row["source_grp"]).astype(float)
    score += (s["petitioner"].map(cb.party_group) == row["pet_group"]).astype(float)
    score += (s["respondent"].map(cb.party_group) == row["resp_group"]).astype(float)
    lc = pd.to_numeric(s["lcDispositionDirection"], errors="coerce").fillna(3).astype(int).astype(str)
    score += (lc == str(row["lc_dir"])).astype(float)
    score += (s["term"] - since) / max(1, term - since)  # prefer recent
    s["_score"] = score
    s = s.sort_values("_score", ascending=False).head(k)
    out = []
    for _, r in s.iterrows():
        votes = f"{int(r['majVotes'])}-{int(r['minVotes'])}" if pd.notna(r.get("majVotes")) else ""
        out.append(dict(
            name=nice_name(r["caseName"]), term=int(r["term"]), cite=r.get("usCite") if pd.notna(r.get("usCite")) else "",
            winner="petitioner" if r["y"] == 1 else "respondent", votes=votes,
            issue=cb.issue_label(r["issue"]), link=courtlistener_link(r.get("usCite"), r["caseName"]),
        ))
    return out


def similar_summary(sim):
    if not sim:
        return None
    w = sum(1 for s in sim if s["winner"] == "petitioner")
    return f"Petitioners won {w} of the {len(sim)} most similar decided cases."


def confidence_label(p):
    q = max(p, 1 - p)
    if q >= 0.75:
        return "higher"
    if q >= 0.65:
        return "moderate"
    return "low"


def explain_all(model_contribs, X, cases):
    out = {}
    for idx in X.index:
        row = X.loc[idx]
        sim = similar_cases(cases, row)
        out[idx] = dict(reasons=reasons(model_contribs.loc[idx], row), similar=sim,
                        similar_summary=similar_summary(sim))
    return out


__all__ = ["explain_all", "reasons", "similar_cases", "confidence_label", "np"]
