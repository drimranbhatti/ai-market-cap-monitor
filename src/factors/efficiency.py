"""Input-oriented envelopment relative to contemporaneously observed firms."""

import numpy as np
from scipy.optimize import linprog


def efficiency(inputs, outputs, variable=False):
    x = np.asarray(inputs, float)
    y = np.asarray(outputs, float)
    n = len(x)
    scores = np.full(n, np.nan)
    valid = (
        np.isfinite(x).all(axis=1) & np.isfinite(y).all(axis=1) & (x > 0).all(axis=1) & (y > 0).all(axis=1)
    )
    xx, yy = x[valid], y[valid]
    if len(xx) < 3:
        return scores
    xx = xx / xx.mean(axis=0)
    yy = yy / yy.mean(axis=0)
    count = len(xx)
    for j, i in enumerate(np.flatnonzero(valid)):
        a = np.vstack([np.column_stack([xx.T, -xx[j]]), np.column_stack([-yy.T, np.zeros(yy.shape[1])])])
        b = np.r_[np.zeros(xx.shape[1]), -yy[j]]
        result = linprog(
            np.r_[np.zeros(count), 1],
            A_ub=a,
            b_ub=b,
            A_eq=[np.r_[np.ones(count), 0]] if variable else None,
            b_eq=[1] if variable else None,
            bounds=(0, None),
            method="highs",
        )
        if result.success:
            scores[i] = result.x[-1]
    return scores
