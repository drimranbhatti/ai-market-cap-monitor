import numpy as np
import pandas as pd
from scipy.optimize import least_squares
from scipy.stats import norm


def merton(equity, vol, debt, rate=0.035):
    if not np.isfinite([equity, vol, debt]).all() or min(equity, vol, debt) <= 0:
        return np.nan
    # Normalize by equity. Solve the equity call-value and volatility equations.
    debt = debt / equity

    def resid(z):
        asset, sigma = np.exp(z)
        d1 = (np.log(asset / debt) + rate + 0.5 * sigma * sigma) / sigma
        return [
            asset * norm.cdf(d1) - debt * np.exp(-rate) * norm.cdf(d1 - sigma) - 1,
            asset * norm.cdf(d1) * sigma - vol,
        ]

    fit = least_squares(resid, np.log([1 + debt, vol / (1 + debt)]), max_nfev=30)
    asset, sigma = np.exp(fit.x)
    return (
        (np.log(asset / debt) + rate - 0.5 * sigma**2) / sigma if np.linalg.norm(fit.fun) < 0.001 else np.nan
    )


def compute(fin, year, prior):
    result = pd.DataFrame(index=fin.index)
    result["profit_persistence"] = np.nan
    annual = pd.DataFrame({"profit": fin.income / fin.assets, "year": year}).dropna().drop_duplicates("year")
    for i in range(4, len(annual)):
        sample = annual.profit.iloc[max(0, i - 7) : i + 1].to_numpy()
        slope = np.linalg.lstsq(
            np.column_stack([np.ones(len(sample) - 1), sample[:-1]]), sample[1:], rcond=None
        )[0][1]
        result.loc[year == annual.year.iloc[i], "profit_persistence"] = slope
    result["ohlson_nominal_proxy"] = (
        -1.32
        - 0.407 * np.log(fin.assets / 1e6)
        + 6.03 * fin.liabilities / fin.assets
        - 1.43 * (fin.current_assets - fin.current_liabilities) / fin.assets
        + 0.0757 * fin.current_liabilities / fin.current_assets
        - 1.72 * (fin.liabilities > fin.assets)
        - 2.37 * fin.income / fin.assets
        - 1.83 * fin.ocf / fin.liabilities
        + 0.285 * ((fin.income < 0) & (prior(fin.income) < 0))
        - 0.521 * (fin.income - prior(fin.income)) / (fin.income.abs() + prior(fin.income).abs())
    )
    return result
