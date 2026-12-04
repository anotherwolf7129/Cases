"""Labels and groupings for SCDB codes.

Labels come from the SCDB online codebook, https://scdb.la.psu.edu/online-codebook/
Party labels are shortened; codes not listed fall back to their group name.
"""

import pathlib

_HERE = pathlib.Path(__file__).parent


def _load(name):
    out = {}
    for line in (_HERE / name).read_text().splitlines():
        if ":" in line:
            k, v = line.split(":", 1)
            out[int(k)] = v.strip()
    return out


ISSUE = _load("codebook_issue.txt")
PARTY = _load("codebook_party.txt")

ISSUE_AREA = {
    1: "Criminal Procedure", 2: "Civil Rights", 3: "First Amendment", 4: "Due Process",
    5: "Privacy", 6: "Attorneys", 7: "Unions", 8: "Economic Activity", 9: "Judicial Power",
    10: "Federalism", 11: "Interstate Relations", 12: "Federal Taxation", 13: "Miscellaneous",
    14: "Private Action",
}

LC_DISPOSITION = {
    1: "stay, petition, or motion granted", 2: "affirmed", 3: "reversed",
    4: "reversed and remanded", 5: "vacated and remanded",
    6: "affirmed and reversed (or vacated) in part",
    7: "affirmed and reversed (or vacated) in part and remanded", 8: "vacated",
    9: "petition denied or appeal dismissed", 10: "modified", 11: "remanded",
    12: "unusual disposition",
}

CERT_REASON = {
    1: "no cert (other route)", 2: "federal court conflict",
    3: "federal court conflict and important question", 4: "putative conflict",
    5: "federal-state court conflict", 6: "state court conflict",
    7: "federal court confusion", 8: "state court confusion",
    9: "federal and state court confusion", 10: "important question",
    11: "to resolve question presented", 12: "no reason given", 13: "other reason",
}

CIRCUITS = {
    8: "Federal Circuit", 21: "First Circuit", 22: "Second Circuit", 23: "Third Circuit",
    24: "Fourth Circuit", 25: "Fifth Circuit", 26: "Sixth Circuit", 27: "Seventh Circuit",
    28: "Eighth Circuit", 29: "Ninth Circuit", 30: "Tenth Circuit", 31: "Eleventh Circuit",
    32: "D.C. Circuit",
}

# --- groupings -------------------------------------------------------------

_FED_GOV = {1, 14, 22, 23, 27} | set(range(300, 500))
_STATE_LOCAL_GOV = {2, 3, 4, 5, 6, 7, 15, 16, 17, 18, 19, 20, 21, 26, 28}
_GOV_PEOPLE = {8, 9, 10, 11, 12, 13, 25}
_CRIMINAL = {100, 110, 126, 136, 137, 169, 213, 215, 217}
_BUSINESS = {
    101, 103, 104, 105, 108, 109, 113, 114, 115, 116, 117, 118, 119, 120, 121, 122, 124, 125,
    128, 132, 133, 139, 141, 143, 144, 146, 147, 148, 151, 156, 157, 158, 160, 161, 167, 171,
    176, 178, 181, 184, 187, 189, 190, 191, 194, 198, 203, 205, 209, 216, 219, 220, 221, 225,
    228, 231, 232, 233, 234, 235, 238, 242, 243, 245, 246, 252, 255, 259,
}
_ORG = {107, 130, 131, 149, 150, 192, 201, 207, 249}


def party_group(code):
    try:
        c = int(code)
    except (TypeError, ValueError):
        return "unknown"
    if c in _FED_GOV:
        return "federal government"
    if c in _STATE_LOCAL_GOV:
        return "state or local government"
    if c in _GOV_PEOPLE:
        return "government employee"
    if c in _CRIMINAL:
        return "criminal defendant or prisoner"
    if c in _BUSINESS:
        return "business"
    if c in _ORG:
        return "organization"
    if 100 <= c < 300:
        return "private individual"
    return "other"


def party_label(code):
    try:
        c = int(code)
    except (TypeError, ValueError):
        return "unknown"
    return PARTY.get(c, party_group(c))


def source_group(code):
    try:
        c = int(code)
    except (TypeError, ValueError):
        return "unknown"
    if c in CIRCUITS:
        return CIRCUITS[c]
    if c == 300:
        return "state supreme court"
    if c in (301, 302):
        return "other state court"
    if 41 <= c <= 187:
        return "federal district court"
    return "other court"


def issue_label(code):
    try:
        return ISSUE.get(int(code), f"issue {int(code)}")
    except (TypeError, ValueError):
        return "unknown issue"
