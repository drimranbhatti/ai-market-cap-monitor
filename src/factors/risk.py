"""Trailing risk measures with calendar-week windows and no future labels."""

import numpy as np
import pandas as pd
from scipy.stats import genpareto


def lppls(log_price):
    # Profile linear coefficients for a bounded grid of nonlinear parameters.
    fits = []
    for n in (26, 39, 52, 65):
        y = log_price[-n:]
        mask = np.isfinite(y)
        if len(y) != n or mask.sum() < 0.85 * n:
            continue
        t = np.arange(n)[mask]
        best = (np.inf, False)
        for ahead in (2, 6, 12):
            tau = n - 1 + ahead - t
            for m in (0.25, 0.55, 0.8):
                for omega in (6.0, 9.0, 12.0):
                    power = tau**m
                    design = np.column_stack(
                        [
                            np.ones(len(t)),
                            power,
                            power * np.cos(omega * np.log(tau)),
                            power * np.sin(omega * np.log(tau)),
                        ]
                    )
                    coef = np.linalg.lstsq(design, y[mask], rcond=None)[0]
                    error = np.square(design @ coef - y[mask]).mean()
                    damping = m * abs(coef[1]) / (omega * np.hypot(*coef[2:]) + 1e-12)
                    if error < best[0]:
                        best = (
                            error,
                            coef[1] < 0 and damping >= 1 and omega * np.log(tau[0] / tau[-1]) >= 2 * np.pi,
                        )
        fits.append(best[1])
    return np.mean(fits) if fits else np.nan


def tail_stats(r):
    out = {}
    for level in (0.95, 0.99):
        q = r.rolling(104, min_periods=80).quantile(1 - level)
        out[f"var_{int(level * 100)}"] = -q
        out[f"es_{int(level * 100)}"] = -r.rolling(104, min_periods=80).apply(
            lambda x: x[x <= np.nanquantile(x, 1 - level)].mean(), raw=True
        )
    return pd.DataFrame(out)


def diagnostics(basket, prices):
    from arch import arch_model
    from hmmlearn.hmm import GaussianHMM

    r = np.log(basket.cap).diff()
    out = {}
    sample = r.dropna() * 100
    if len(sample) < 80:
        return out
    for name, model, o in [("garch", "GARCH", 0), ("gjr", "GARCH", 1), ("egarch", "EGARCH", 1)]:
        fit = arch_model(sample, vol=model, p=1, o=o, q=1, rescale=False).fit(disp="off", show_warning=False)
        out[name + "_volatility"] = float(fit.conditional_volatility.iloc[-1] * np.sqrt(52) / 100)
        if o:
            out[name + "_leverage"] = float(fit.params["gamma[1]"])
    data = sample.to_numpy()[:, None]
    model = GaussianHMM(n_components=3, covariance_type="diag", n_iter=100, random_state=42).fit(data)
    probs = model.predict_proba(data)[-1][np.argsort(model.covars_.ravel())]
    out.update(
        dict(zip(["low_vol_probability", "mid_vol_probability", "high_vol_probability"], map(float, probs)))
    )
    losses = -sample.to_numpy()
    threshold = np.quantile(losses, 0.9)
    out["evt_shape"] = float(genpareto.fit(losses[losses > threshold] - threshold, floc=0)[0])
    return out
