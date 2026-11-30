import numpy as np
import pandas as pd
from scipy.optimize import least_squares


def fit_curve(row):
    tenor = np.array([0.25, 0.5, 1, 2, 3, 5, 7, 10, 20, 30])
    y = row.to_numpy(float)
    valid = np.isfinite(y)
    if valid.sum() < 7:
        return [np.nan] * 4
    t = tenor[valid]

    def residual(p):
        l1 = -np.expm1(-t / p[4]) / (t / p[4])
        l2 = -np.expm1(-t / p[5]) / (t / p[5])
        return p[0] + p[1] * l1 + p[2] * (l1 - np.exp(-t / p[4])) + p[3] * (l2 - np.exp(-t / p[5])) - y[valid]

    return least_squares(
        residual, [3, -1, 1, 0.1, 2, 7], bounds=([-20] * 4 + [0.1, 0.5], [30] * 4 + [10, 30]), max_nfev=80
    ).x[:4]


def compute(index, macro):
    d = pd.DataFrame(index=index)
    for name, s in macro.items():
        max_age = 100 if name in ("GDP", "BOGZ1LM883164115Q") else 40 if name == "M2SL" else 10
        s = s[~s.index.duplicated(keep="last")].sort_index()
        d[name] = s.reindex(index, method="ffill", tolerance=pd.Timedelta(days=max_age))
    tenors = ["DGS3MO", "DGS6MO", "DGS1", "DGS2", "DGS3", "DGS5", "DGS7", "DGS10", "DGS20", "DGS30"]
    if set(tenors) <= set(d):
        fit = d[tenors].apply(fit_curve, axis=1, result_type="expand")
        fit.columns = ["nss_level", "nss_slope", "nss_curvature1", "nss_curvature2"]
        d = d.join(fit)
    if "M2SL" in d:
        d["m2_growth"] = d.M2SL.pct_change(52, fill_method=None)
    return d.add_prefix("K__")
