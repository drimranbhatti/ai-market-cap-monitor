"""Expanding calendar-week folds. An outcome is eligible only after maturity."""

import logging
from collections import defaultdict

import numpy as np
import pandas as pd
from threadpoolctl import threadpool_limits

from models.core import (
    ARIMA,
    ETS,
    Drift,
    ElasticNetModel,
    Fold,
    GradientBoosting,
    QuantileForest,
    RandomWalk,
    SeasonalNaive,
    XGBoost,
)
from models.neural import LSTM, NBEATS, TCN
from monitor.sources import CONFIG

MODELS = [
    RandomWalk,
    Drift,
    SeasonalNaive,
    ARIMA,
    ETS,
    ElasticNetModel,
    GradientBoosting,
    XGBoost,
    QuantileForest,
    LSTM,
    TCN,
    NBEATS,
]


def transform(x, y, now):
    # Fold-local robust scaling, correlation pruning and temporally stable relevance.
    import warnings

    with warnings.catch_warnings():
        warnings.simplefilter("ignore", RuntimeWarning)
        lo, med, hi = np.nanquantile(x, [0.01, 0.5, 0.99], axis=0)
    med = np.nan_to_num(med)
    lo = np.where(np.isfinite(lo), lo, med)
    hi = np.where(np.isfinite(hi), hi, med)

    def fill(a):
        return np.clip(np.where(np.isfinite(a), a, med), lo, hi)

    a = fill(x)
    mean = a.mean(axis=0)
    std = a.std(axis=0)
    std[std < 1e-9] = 1
    a = (a - mean) / std
    z = (fill(now) - mean) / std

    def relevance(indices):
        sub = a[indices]
        centered = y[indices] - y[indices].mean()
        return (
            (sub - sub.mean(axis=0)).T
            @ centered
            / (len(sub) * (sub.std(axis=0) + 1e-8) * (centered.std() + 1e-8))
        )

    early, late = np.array_split(np.arange(len(y)), 2)
    r, s = relevance(early), relevance(late)
    score = np.where(r * s > 0, np.minimum(abs(r), abs(s)), 0)
    keep = list(range(8))
    for j in np.argsort(-score):
        if j < 8 or score[j] == 0:
            continue
        if max(abs(a[:, j] @ a[:, keep]) / len(a)) < 0.9:
            keep.append(j)
        if len(keep) >= 20:
            break
    return a[:, keep], z[keep]


def features(basket, panel):
    cap = np.log(basket.cap)
    r = cap.diff()
    history = pd.concat([r.shift(i) for i in range(7, -1, -1)], axis=1)
    history.columns = [f"return_lag_{i}" for i in range(7, -1, -1)]
    firm = panel.pivot(
        index="date", columns="ticker", values=["A__momentum_13w", "B__price_sales", "D__ccc_change"]
    )
    firm.columns = [".".join(x) for x in firm]
    return (
        pd.concat([history, basket.filter(regex="__"), firm], axis=1)
        .astype(float)
        .replace([np.inf, -np.inf], np.nan)
    )


def run_backtest(basket, panel, models=MODELS, target="capitalization"):
    levels = np.log(basket.cap.to_numpy())
    dates = basket.index
    x = features(basket, panel).to_numpy()
    rows = []
    with threadpool_limits(limits=1):
        for h in CONFIG["horizons"]:
            history = defaultdict(list)
            labels = np.full(len(levels), np.nan)
            labels[:-h] = levels[h:] - levels[:-h]
            for i in range(h, len(levels)):
                if dates[i] < pd.Timestamp(CONFIG["backtest_start"]) or not np.isfinite(levels[i]):
                    continue
                valid = np.flatnonzero(np.isfinite(labels[: i - h + 1]))
                if len(valid) < 32:
                    continue
                a, now = transform(x[valid], labels[valid], x[i])
                f = Fold(levels[: i + 1], a, labels[valid], now, h)
                predictions = {}
                past = {}
                for cls in models:
                    model = cls().fit(f)
                    point = model.predict()
                    if not np.isfinite(point):
                        continue
                    name = cls.__name__
                    matured = [(j, err) for j, err in history[name] if i - 52 < j + h <= i]
                    residuals = np.array([err for _, err in matured])
                    if isinstance(model, QuantileForest):
                        q = model.quantiles()
                    else:
                        errors = (
                            residuals if len(residuals) >= 12 else labels[valid] - np.median(labels[valid])
                        )
                        q = point + np.quantile(errors, [0.1, 0.5, 0.9])
                    predictions[name] = (point, q)
                    past[name] = dict(matured)
                winners = {}
                for name, errors in past.items():
                    keys = errors.keys() & past["RandomWalk"].keys()
                    if len(keys) < 12:
                        continue

                    # Rank in USD on matched, matured issuances.
                    def mae(which):
                        return np.mean(
                            [abs(np.exp(levels[j + h]) * (-np.expm1(-past[which][j]))) for j in keys]
                        )

                    m = mae(name)
                    if m < mae("RandomWalk"):
                        winners[name] = 1 / max(m, 1e-12)
                weights = (
                    {k: v / sum(winners.values()) for k, v in winners.items()}
                    if winners
                    else {"RandomWalk": 1.0}
                )
                predictions["Ensemble"] = (
                    sum(w * predictions[k][0] for k, w in weights.items()),
                    sum(w * predictions[k][1] for k, w in weights.items()),
                )
                base = np.exp(levels[i])
                scale = np.nanmean(abs(np.diff(np.exp(levels[: i + 1]))))
                for name, (point, q) in predictions.items():
                    actual = labels[i]
                    # Stored separately, accessed for training or selection only after maturity.
                    if np.isfinite(actual):
                        history[name].append((i, actual - point))
                    rows.append(
                        dict(
                            target=target,
                            origin=dates[i],
                            due=dates[i] + pd.Timedelta(weeks=h),
                            model=name,
                            horizon=h,
                            base=base,
                            scale=scale,
                            point=base * np.exp(point),
                            q10=base * np.exp(q[0]),
                            q50=base * np.exp(q[1]),
                            q90=base * np.exp(q[2]),
                            actual=base * np.exp(actual) if np.isfinite(actual) else np.nan,
                        )
                    )
            logging.info("Finished %s-week walk-forward", h)
    return pd.DataFrame(rows)
