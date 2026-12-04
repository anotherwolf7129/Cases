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


def us_amicus(detail):
    """+1 if the United States argued as amicus for the petitioner, -1 for the respondent, else 0."""
    for a in detail.get("advocates") or []:
        desc = ((a or {}).get("advocate_description") or "").lower()
        if "united states" in desc and "amicus" in desc:
            if "supporting the petitioner" in desc or "supporting petitioner" in desc \
                    or "supporting the appellant" in desc:
                return 1
            if "supporting the respondent" in desc or "supporting respondent" in desc \
                    or "supporting the appellee" in desc:
                return -1
    return 0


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
    tot = {"pet_turns": 0, "resp_turns": 0, "pet_words": 0, "resp_words": 0,
           "pet_seconds": 0.0, "resp_seconds": 0.0}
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
            turns = sec.get("turns") or []
            try:
                tot[f"{side}_seconds"] += max(0.0, float(turns[-1]["stop"]) - float(turns[0]["start"]))
            except (KeyError, TypeError, ValueError, IndexError):
                pass
            for turn in turns:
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


def _rate_diff(resp, pet, resp_t, pet_t):
    """Difference in per-minute rates, scaled to [-1, 1]. Falls back to raw shares without times."""
    if resp_t > 60 and pet_t > 60:
        r, p = resp / resp_t, pet / pet_t
    else:
        r, p = resp, pet
    return (r - p) / (r + p) if (r + p) else 0.0


def summarize(tot, per_j):
    """Scale-free features. Positive values mean the respondent was questioned more.

    Counts are taken per minute of each side's time at the lectern, so a side that had
    more lawyers (for example the Solicitor General as amicus) or a rebuttal is not
    counted as questioned more just because it spoke longer.
    """
    if tot is None:
        return dict(arg_turn_diff=float("nan"), arg_word_diff=float("nan"),
                    arg_justices_tilt=float("nan"))
    pt, rt = tot.get("pet_seconds", 0), tot.get("resp_seconds", 0)
    tilt = 0
    for v in per_j.values():
        if v["pet"] + v["resp"] < 25:
            continue  # a justice who barely spoke tells us little
        tilt += 1 if _rate_diff(v["resp"], v["pet"], rt, pt) > 0 else -1
    return dict(
        arg_turn_diff=_rate_diff(tot["resp_turns"], tot["pet_turns"], rt, pt),
        arg_word_diff=_rate_diff(tot["resp_words"], tot["pet_words"], rt, pt),
        arg_justices_tilt=float(tilt),
    )
