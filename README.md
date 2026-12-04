# Cases

Forecasts for pending U.S. Supreme Court cases, with the reasons behind each forecast.

The current forecasts are in [predictions/OT2026.md](predictions/OT2026.md). Each one gives
the probability that the petitioner wins, how often forecasts that strong were right in past
terms, the factors that pushed it one way or the other, and the most similar cases the Court
has already decided.

## The rule this project follows

A forecast may only use what was knowable before the decision. Many published "judgment
prediction" models learn from facts that the court wrote after it decided, so they predict
the past rather than the future. Here every input is either known before the ruling
(the parties, the lower court and what it did, the issue, the line-up at oral argument and
what the justices said there) or computed from earlier terms only.

Forecasts are committed to this repository before the Court rules and are never edited
afterward. The git history is the timestamp. A weekly workflow records each decision as it
comes in and keeps a running score.

## How it works

1. **Training data.** The [Supreme Court Database](https://scdb.la.psu.edu/) codes every
   case decided from 1946 to 2025 (parties, source court, lower court ruling, issue, outcome,
   and each justice's vote).
2. **Features.** For each case the model sees the parties and source court, what the court
   below did and the ideological direction of that ruling, how often petitioners have won on
   that issue and from that court in earlier terms, and how the sitting justices voted over
   the previous six terms.
3. **Oral argument.** From [Oyez](https://www.oyez.org/) transcripts it counts how many times
   the justices spoke and how many words they used during each side's time, per minute at the
   lectern, and whether the United States argued as amicus for either side. The side the
   justices question more usually loses.
4. **Model.** A small gradient boosted tree model (LightGBM). The reasons come from TreeSHAP
   contributions, stated with the real historical rates behind each factor.

## How good is it

See [results/backtest.md](results/backtest.md). Every term since 1970 was predicted by a
model trained only on earlier terms.

The honest summary is that the Supreme Court is hard to beat by picking winners. The Court
reverses about two thirds of the cases it takes, so "the petitioner always wins" is right
about 68% of the time in recent terms. The model scores 69.4% over 2016 to 2025, only a
little above that baseline. Where it adds more is in its probabilities. Its Brier score
(0.207) is clearly better than the base rate's (0.217), and its strongest forecasts were
right 79% of the time from 2000 to 2025. When it picks the respondent it has been right only
about half the time, so treat those forecasts as "this one is closer than usual."

For comparison, the best known academic model of this kind reached 70.2% case accuracy over
1816 to 2015 (Katz, Bommarito and Blackman, *PLOS ONE*, 2017).

## Known limits

- SCDB codes a case's issue and the direction of the lower court ruling after reading the
  Court's opinion, so the historical training data may carry a little hindsight. For pending
  cases these are coded from the question presented and the lower court ruling, following
  how SCDB coded similar decided cases (see the notes in `data/pending/OT2026.csv`).
- Forecasts made before a case is argued, or before Oyez posts the transcript, do not use the
  oral argument signals and are weaker.
- This is a research project, not legal advice.

## Running it

```sh
pip install -r requirements.txt
# put the two SCDB CSV files in data/raw/ (see data/README.md)
python scripts/evaluate.py          # backtest, writes results/
python scripts/predict.py           # forecasts for data/pending/OT2026.csv
```

To add a newly argued case, code it in `data/pending/OT2026.csv` and run `predict.py`.
Existing forecasts are kept as they were.

## Data credits

Harold J. Spaeth, Lee Epstein, et al. *Supreme Court Database*, 2026 Release 01.
Oyez (oyez.org), a project of Cornell's Legal Information Institute, Justia, and Chicago-Kent
College of Law, licensed CC BY-NC. Historical transcripts via
[walkerdb/supreme_court_transcripts](https://github.com/walkerdb/supreme_court_transcripts).
