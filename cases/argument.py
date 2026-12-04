"""Oral argument features from Oyez transcripts.

Oral argument happens before the Court decides, so what the justices say there
is fair game for a forecast. Research has long found that the side the justices
question more, and talk at more, tends to lose. For each case we count, for the
petitioner's side and the respondent's side separately:

  turns   how many times a justice spoke while that side was at the lectern
  words   how many words the justices spoke in that time

and the same word counts per justice. Amicus counsel are assigned to the side
they support. Rebuttal counts for the petitioner.

Standard library only, so it can run in CI on freshly fetched Oyez data.
"""

import re


def advocate_sides(detail):
    sides = {}
    for a in detail.get("advocates") or []:
        if not a or not a.get("advocate"):
            continue
        desc = (a.get("advocate_description") or "").lower()
        if "supporting the petitioner" in desc or "supporting petitioner" in desc \
                or "supporting the appellant" in desc:
            side = "pet"
        elif "supporting the respondent" in desc or "supporting respondent" in desc \
                or "supporting the appellee" in desc:
            side = "resp"
        elif "petitioner" in desc or "appellant" in desc:
            side = "pet"
        elif "respondent" in desc or "appellee" in desc:
            side = "resp"
        else:
            continue
        sides[a["advocate"].get("identifier") or a["advocate"].get("name")] = side
        sides[a["advocate"].get("name")] = side
    return sides


def _is_justice(speaker):
    roles = (speaker or {}).get("roles") or []
    if isinstance(roles, dict):
        roles = list(roles.values())
    return any(isinstance(r, dict) and r.get("type") == "scotus_justice" for r in roles)


def _words(turn):
    return sum(len(re.findall(r"\w+", b.get("text") or "")) for b in turn.get("text_blocks") or [])


def argument_features(detail, transcripts):
    """Return a dict of case-level counts and a dict of per-justice word counts by side."""
    sides = advocate_sides(detail)
    tot = {"pet_turns": 0, "resp_turns": 0, "pet_words": 0, "resp_words": 0}
    per_j = {}
    found = False
    for t in transcripts:
        tr = (t or {}).get("transcript") or {}
        for sec in tr.get("sections") or []:
            side = None
            for turn in sec.get("turns") or []:
                sp = turn.get("speaker")
                if sp and not _is_justice(sp):
                    side = sides.get(sp.get("identifier")) or sides.get(sp.get("name"))
                    if side:
                        break
            if not side:
                continue
            found = True
            for turn in sec.get("turns") or []:
                sp = turn.get("speaker")
                if not _is_justice(sp):
                    continue
                w = _words(turn)
                tot[f"{side}_turns"] += 1
                tot[f"{side}_words"] += w
                j = per_j.setdefault(sp.get("name"), {"pet": 0, "resp": 0})
                j[side] += w
    if not found:
        return None, None
    return tot, per_j


def summarize(tot, per_j):
    """Scale-free features. Positive values mean the respondent was questioned more."""
    if tot is None:
        return dict(arg_turn_diff=float("nan"), arg_word_diff=float("nan"),
                    arg_justices_tilt=float("nan"))
    tt = tot["pet_turns"] + tot["resp_turns"]
    tw = tot["pet_words"] + tot["resp_words"]
    tilt = 0
    for v in per_j.values():
        if v["pet"] + v["resp"] < 25:
            continue  # a justice who barely spoke tells us little
        tilt += 1 if v["resp"] > v["pet"] else -1
    return dict(
        arg_turn_diff=(tot["resp_turns"] - tot["pet_turns"]) / tt if tt else 0.0,
        arg_word_diff=(tot["resp_words"] - tot["pet_words"]) / tw if tw else 0.0,
        arg_justices_tilt=float(tilt),
    )
