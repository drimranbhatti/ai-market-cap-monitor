import numpy as np
import pandas as pd
from scipy.optimize import linprog


def matrix(d):
    x = np.column_stack([d.assets, d.revenue - d.cogs - d.ebit, d.capex, d.rnd])
    y = d[["revenue", "ebit"]].to_numpy()
    return x, y


def distances(frontier, subjects):
    x, y = matrix(frontier)
    valid = np.isfinite(x).all(1) & np.isfinite(y).all(1) & (x > 0).all(1) & (y > 0).all(1)
    x, y = x[valid], y[valid]
    scores = pd.Series(np.nan, index=subjects.ticker)
    if len(x) < 3:
        return scores
    sx, sy = x.mean(0), y.mean(0)
    x, y = x / sx, y / sy
    xx, yy = matrix(subjects)
    for name, inputs, outputs in zip(subjects.ticker, xx / sx, yy / sy, strict=True):
        if not (
            np.isfinite(inputs).all() and np.isfinite(outputs).all() and min(inputs) > 0 and min(outputs) > 0
        ):
            continue
        mat = np.vstack([np.column_stack([x.T, -inputs]), np.column_stack([-y.T, np.zeros(len(outputs))])])
        fit = linprog(
            np.r_[np.zeros(len(x)), 1],
            A_ub=mat,
            b_ub=np.r_[np.zeros(len(inputs)), -outputs],
            bounds=(0, None),
        )
        if fit.success:
            scores[name] = fit.x[-1]
    return scores


def malmquist(d):
    yearly = d[(d.date + pd.Timedelta(days=7)).dt.year != d.date.dt.year]
    previous = None
    for day, current in yearly.groupby("date"):
        if previous is not None:
            now_old = distances(previous, current)
            old_old = distances(previous, previous)
            now_now = distances(current, current)
            old_now = distances(current, previous)
            result = np.sqrt((now_old / old_old) * (now_now / old_now))
            active = d.date.between(day, day + pd.Timedelta(days=365))
            d.loc[active, "M__malmquist"] = d.loc[active, "ticker"].map(result)
        previous = current
    return d
