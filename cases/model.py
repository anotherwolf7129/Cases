"""Train the forecaster and evaluate it the honest way: one term at a time.

For each test term t the model is trained only on terms before t, then asked to
predict term t. That mirrors how a real forecast works and keeps later
decisions from leaking into earlier predictions.
"""

import lightgbm as lgb
import numpy as np
import pandas as pd

from .features import CATEGORICAL, FEATURES, to_model_frame

PARAMS = dict(
    objective="binary", learning_rate=0.03, n_estimators=400, num_leaves=15,
    min_child_samples=40, subsample=0.8, subsample_freq=1, colsample_bytree=0.8,
    reg_lambda=1.0, cat_smooth=20, verbose=-1, random_state=7,
)


def fit(X):
    m = lgb.LGBMClassifier(**PARAMS)
    cats = list(CATEGORICAL)
    M = to_model_frame(X)
    m.fit(M, X["y"], categorical_feature=cats)
    m._cats = {c: M[c].cat.categories for c in cats}
    return m


def frame_for(m, X):
    M = X[FEATURES].copy()
    for c, cats in m._cats.items():
        M[c] = pd.Categorical(M[c], categories=cats)
    return M


def predict(m, X):
    return m.predict_proba(frame_for(m, X))[:, 1]


def contributions(m, X):
    """Per-feature contributions in log-odds (TreeSHAP). Last column is the base value."""
    c = m.booster_.predict(frame_for(m, X), pred_contrib=True)
    return pd.DataFrame(c, index=X.index, columns=FEATURES + ["_base"])


def rolling_eval(X, first_test=1970, min_train_term=1946):
    rows = []
    preds = pd.Series(np.nan, index=X.index)
    for t in sorted(X["term"].unique()):
        if t < first_test:
            continue
        train = X[(X["term"] < t) & (X["term"] >= min_train_term)]
        test = X[X["term"] == t]
        m = fit(train)
        p = predict(m, test)
        preds.loc[test.index] = p
        # null model from Katz et al.: predict the most common outcome of the last 10 terms
        recent = X[(X["term"] < t) & (X["term"] >= t - 10)]
        null_pred = int(recent["y"].mean() >= 0.5)
        rows.append(dict(
            term=t, n=len(test),
            model_acc=float(((p >= 0.5) == test["y"]).mean()),
            always_petitioner_acc=float(test["y"].mean()),
            null10_acc=float((test["y"] == null_pred).mean()),
            brier=float(np.mean((p - test["y"]) ** 2)),
        ))
    return pd.DataFrame(rows), preds
