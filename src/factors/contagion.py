"""Bivariate and system risk diagnostics, evaluated at a single weekly cutoff."""

import numpy as np
import pandas as pd
from arch import arch_model
from scipy.optimize import minimize
from scipy.special import xlogy
from scipy.stats import chi2, multivariate_t, norm, rankdata, t


def dcc(pair: pd.DataFrame) -> float:
    residuals = []
    for col in pair:
        fit = arch_model(100 * pair[col], p=1, q=1, rescale=False).fit(disp="off", show_warning=False)
        residuals.append(fit.std_resid.to_numpy())
    z = np.column_stack(residuals)
    base = np.cov(z.T)

    def evaluate(params, forecast=False):
        a, b = params
        q = base.copy()
        loss = 0.0
        for obs in z:
            rho = np.clip(q[0, 1] / np.sqrt(q[0, 0] * q[1, 1]), -0.999, 0.999)
            det = 1 - rho * rho
            loss += np.log(det) + (obs @ obs - 2 * rho * np.prod(obs)) / det
            q = (1 - a - b) * base + a * np.outer(obs, obs) + b * q
        return q[0, 1] / np.sqrt(q[0, 0] * q[1, 1]) if forecast else loss

    fit = minimize(
        evaluate,
        [0.03, 0.92],
        bounds=[(0.0001, 0.4), (0.01, 0.998)],
        constraints=[{"type": "ineq", "fun": lambda x: 0.999 - sum(x)}],
    )
    return float(evaluate(fit.x, True)) if fit.success else np.nan


def copula(pair):
    u = np.column_stack([rankdata(pair[c]) / (len(pair) + 1) for c in pair])

    def objective(params):
        rho, df = params
        scores = t.ppf(u, df)
        logpdf = multivariate_t.logpdf(scores, shape=[[1, rho], [rho, 1]], df=df) - t.logpdf(scores, df).sum(
            axis=1
        )
        return -sum(logpdf)

    fit = minimize(objective, [0.6, 6], bounds=[(-0.98, 0.98), (2.1, 50)])
    rho, df = fit.x
    return float(2 * t.cdf(-np.sqrt((df + 1) * (1 - rho) / (1 + rho)), df + 1))


def spillover(frame: pd.DataFrame, horizon: int = 10):
    # Fit VAR(1) only on pairs of adjacent calendar weeks, then generalized FEVD.
    keep = frame.notna().sum().ge(104)
    frame = frame.loc[:, keep]
    pair = pd.concat([frame, frame.shift()], axis=1).dropna()
    n = frame.shape[1]
    if len(pair) < max(50, 4 * n) or "basket" not in frame:
        return {}
    y = pair.iloc[:, :n].to_numpy()
    x = np.column_stack([np.ones(len(pair)), pair.iloc[:, n:]])
    coef = np.linalg.lstsq(x, y, rcond=None)[0]
    a = coef[1:].T
    sigma = np.cov((y - x @ coef).T)
    phi = np.eye(n)
    num = np.zeros((n, n))
    den = np.zeros(n)
    for _ in range(horizon):
        shock = phi @ sigma
        num += shock**2 / np.diag(sigma)
        den += np.diag(shock @ phi.T)
        phi = phi @ a
    theta = num / den[:, None]
    theta /= theta.sum(axis=1, keepdims=True)
    np.fill_diagonal(theta, 0)
    j = frame.columns.get_loc("basket")
    return {
        "total_spillover_pct": 100 * theta.sum() / n,
        "basket_received_pct": 100 * theta[j].sum(),
        "basket_transmitted_pct": 100 * theta[:, j].sum(),
        "basket_net_pct": 100 * (theta[:, j].sum() - theta[j].sum()),
    }


def coverage_tests(returns, threshold, q):
    d = pd.concat([returns, threshold], axis=1)
    hits = (returns < -threshold).where(d.notna().all(axis=1))
    h = hits.dropna().astype(int)
    if len(h) < 30:
        return {}

    def ll(n, k, p):
        return xlogy(k, p) + xlogy(n - k, 1 - p)

    null = ll(len(h), h.sum(), q)
    mle = ll(len(h), h.sum(), h.mean())
    trans = pd.crosstab(hits.shift(), hits).reindex(index=[False, True], columns=[False, True], fill_value=0)
    total = trans.sum().sum()
    indep = ll(total, trans[True].sum(), trans[True].sum() / total)
    conditional = sum(
        ll(row.sum(), row[True], row[True] / row.sum()) for _, row in trans.iterrows() if row.sum()
    )
    return {
        "observations": len(h),
        "breaches": int(h.sum()),
        "kupiec_p": chi2.sf(max(0, 2 * (mle - null)), 1),
        "christoffersen_p": chi2.sf(max(0, 2 * (mle - null + conditional - indep)), 2),
    }


def compute(b, prices):
    r = np.log(b.cap).diff()
    frame = pd.DataFrame({t: np.log(d.close.resample("W-FRI").last()).diff() for t, d in prices.items()})
    frame["basket"] = r
    out = {}
    for ticker in ("SPY", "TLT"):
        pair = frame[["basket", ticker]].tail(260).dropna()
        if len(pair) >= 80:
            out["dcc_" + ticker] = dcc(pair)
            if ticker == "SPY":
                out["t_copula_tail_dependence"] = copula(pair)
                peak = b.cap.rolling(52, min_periods=26).max()
                crisis = (b.cap / peak < 0.8).reindex(pair.index)
                a, c = pair[~crisis], pair[crisis]
                if min(len(a), len(c)) >= 12:
                    ratio = c.basket.var() / a.basket.var()
                    crude = c.corr().iloc[0, 1]
                    adjusted = crude / np.sqrt(1 + (ratio - 1) * (1 - crude**2))
                    z = (np.arctanh(adjusted) - np.arctanh(a.corr().iloc[0, 1])) / np.sqrt(
                        1 / (len(c) - 3) + 1 / (len(a) - 3)
                    )
                    out["forbes_rigobon_p"] = float(2 * norm.sf(abs(z)))
    universe = [
        "basket",
        *[
            t
            for t in (
                "SMH",
                "SOXX",
                "BOTZ",
                "AIQ",
                "QQQ",
                "SPY",
                "TLT",
                "USO",
                "GLD",
                "NVDA",
                "MSFT",
                "AMD",
                "TSM",
                "ASML",
                "ORCL",
                "MU",
            )
            if t in frame
        ],
    ]
    out.update(spillover(frame[universe].tail(260)))
    # Forecast thresholds use yesterday's rolling distribution, including scale.
    sigma = r.ewm(alpha=0.06, min_periods=26, adjust=False).std().shift()
    innovations = r / sigma
    for confidence in (95, 99):
        q = 1 - confidence / 100
        for name, series, scale in [("historical", r, 1), ("filtered", innovations, sigma)]:
            rolling = series.shift().rolling(156, min_periods=80)
            var = -rolling.quantile(q) * scale
            es = -rolling.apply(lambda v: np.nanmean(v[v <= np.nanquantile(v, q)]), raw=True) * scale
            out[f"{name}_var_{confidence}"] = float(var.iloc[-1])
            out[f"{name}_es_{confidence}"] = float(es.iloc[-1])
            out[f"{name}_tests_{confidence}"] = coverage_tests(r, var, q)
    return out
