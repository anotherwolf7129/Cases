# Data

## Supreme Court Database (added by hand)

The forecaster learns from the [Supreme Court Database](https://scdb.la.psu.edu/) (SCDB),
Modern release 2026-01, which covers the 1946 through 2025 terms. Its site does not allow
automated downloads and does not grant a license to redistribute the files, so they are not
committed here. Download these two files by hand from
<https://scdb.la.psu.edu/data/2026-release-01/> and place them (plain or gzipped) in `data/raw/`:

| File | Where on the download page |
|---|---|
| `SCDB_2026_01_caseCentered_Docket.csv` | Case Centered Data, "CSV, Organized by Docket" |
| `SCDB_2026_01_justiceCentered_Docket.csv` | Justice Centered Data, "CSV, Organized by Docket" |

Cite as: Harold J. Spaeth, Lee Epstein, et al. *Supreme Court Database*, 2026 Release 01.

## Oyez (fetched automatically)

`data/raw/oyez_<term>/` holds case summaries for the term being forecast, from the
[Oyez](https://www.oyez.org/) public API, refreshed weekly by the "Fetch data and score"
workflow. Oyez content is licensed CC BY-NC to Oyez, Inc.

## Pending cases

`data/pending/OT<term>.csv` codes each argued, undecided case in the SCDB scheme
(parties, source court, what the court below did, the direction of that ruling, and the issue).
Coding uses only what was public before the decision: the Oyez summary of facts and the
question presented, and the lower court's ruling. Each row has a note saying what the court
below did.

## Oral argument features

`data/argument_features.csv` holds counts derived from Oyez argument transcripts: how many
times the justices spoke, and how many words they used, while each side argued. Past terms
(2000 to 2025) were computed from the Oyez mirror at
<https://github.com/walkerdb/supreme_court_transcripts>; the current term is updated by the
weekly workflow. Only the counts are committed, not the transcripts.
