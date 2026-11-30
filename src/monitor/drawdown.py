import numpy as np
import pandas as pd
from sklearn.ensemble import HistGradientBoostingClassifier
from sklearn.impute import SimpleImputer
from sklearn.linear_model import LogisticRegression
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import StandardScaler


def probabilities(b):
    prices = b.cap
    future = pd.concat([prices.shift(-h) for h in range(1, 14)], axis=1)
    # Event = any weekly close 20% below the origin close during the next 13 weeks.
    label = (future.min(axis=1) / prices <= 0.8).where(future.notna().all(axis=1) & prices.notna())
    cols = ["A__momentum_13w", "A__volatility", "A__breadth_above_200d", "B__price_sales", "A__hhi"]
    valid = np.flatnonzero(label.notna())
    if len(valid) < 65:
        return {}
    cut = valid[int(0.7 * len(valid))]
    train = valid[valid + 13 < cut]
    cal = valid[valid >= cut]
    if min(label.iloc[train].nunique(), label.iloc[cal].nunique()) < 2:
        return {}
    models = {
        "logistic": LogisticRegression(max_iter=500),
        "boosting": HistGradientBoostingClassifier(max_iter=40, max_leaf_nodes=5, random_state=42),
    }
    out = {}
    for key, m in models.items():
        clf = make_pipeline(SimpleImputer(), StandardScaler(), m).fit(
            b[cols].iloc[train], label.iloc[train].astype(int)
        )
        pred = clf.predict_proba(b[cols].iloc[cal])[:, 1:2]
        calib = LogisticRegression().fit(pred, label.iloc[cal].astype(int))
        out[key] = float(calib.predict_proba(clf.predict_proba(b[cols].tail(1))[:, 1:2])[0, 1])
    return out
