"""Expanding calendar-week folds. An outcome is eligible only after maturity."""

import logging
from collections import defaultdict

import numpy as np
import pandas as pd
from threadpoolctl import threadpool_limits

from models.core import (
    ARIMA,
    ARIMAX,
    ETS,
    Drift,
    ElasticNetModel,
    Fold,
    GradientBoosting,
    MacroVAR,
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
    ARIMAX,
    MacroVAR,
    ETS,
    ElasticNetModel,
    GradientBoosting,
    XGBoost,
    QuantileForest,
    LSTM,
    TCN,
    NBEATS,
]


def transform(x, y, now, return_columns=False):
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
    if return_columns:
        return a[:, keep], z[keep], keep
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


def run_backtest(
    basket, panel, models=MODELS, target="capitalization", exclude=None, start=None, contributions=None
):
    levels = np.log(basket.cap.to_numpy())
    dates = basket.index
    feature_table = features(basket, panel)
    if exclude:
        feature_table = feature_table.loc[:, ~feature_table.columns.str.startswith(exclude + "__")]
    x = feature_table.to_numpy()
    driver = (
        np.log(basket["K__BOGZ1LM883164115Q"]).diff().to_numpy()[:, None]
        if "K__BOGZ1LM883164115Q" in basket
        else None
    )
    rows = []
    with threadpool_limits(limits=1):
        for h in CONFIG["horizons"]:
            history = defaultdict(list)
            labels = np.full(len(levels), np.nan)
            labels[:-h] = levels[h:] - levels[:-h]
            for i in range(h, len(levels)):
                if dates[i] < pd.Timestamp(start or CONFIG["backtest_start"]) or not np.isfinite(levels[i]):
                    continue
                valid = np.flatnonzero(np.isfinite(labels[: i - h + 1]))
                if len(valid) < 32:
                    continue
                a, now, columns = transform(x[valid], labels[valid], x[i], return_columns=True)
                explanations = {}
                f = Fold(levels[: i + 1], a, labels[valid], now, h)
                f.macro = driver[: i + 1] if driver is not None and exclude != "K" else None
                predictions = {}
                past = {}
                for cls in models:
                    model = cls().fit(f)
                    point = model.predict()
                    if not np.isfinite(point):
                        continue
                    name = cls.__name__
                    if i == len(levels) - 1 and contributions is not None:
                        from monitor.explain import attribute

                        explanations[name] = attribute(model, f, feature_table.columns[columns], point)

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
                if i == len(levels) - 1 and contributions is not None:
                    for name, w in weights.items():
                        for family, impact in explanations[name].items():
                            contributions.append(
                                dict(
                                    origin=dates[i],
                                    target=target,
                                    horizon=h,
                                    model=name,
                                    family=family,
                                    weight=w,
                                    log_return_contribution=w * impact,
                                )
                            )
                    if "XGBoost" in explanations:
                        for family, impact in explanations["XGBoost"].items():
                            contributions.append(
                                dict(
                                    origin=dates[i],
                                    target=target,
                                    horizon=h,
                                    model="XGBoost TreeSHAP",
                                    family=family,
                                    weight=1,
                                    log_return_contribution=impact,
                                )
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
