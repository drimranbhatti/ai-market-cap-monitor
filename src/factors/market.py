import numpy as np
import pandas as pd


def compute(d, spy, shares):
    daily = d.close
    close = daily.resample("W-FRI").last()
    ret = np.log(close).diff()
    market = np.log(spy).diff().reindex(ret.index)
    out = pd.DataFrame(index=close.index)
    for h in (4, 13, 26, 52):
        out[f"momentum_{h}w"] = close.pct_change(h, fill_method=None)
    out["high_distance"] = close / close.rolling(52).max() - 1
    out["volatility"] = ret.rolling(26).std() * np.sqrt(52)
    down = market.where(market < 0)
    out["downside_beta"] = ret.rolling(52, min_periods=12).cov(down) / down.rolling(52, min_periods=12).var()
    beta = ret.rolling(52).cov(market) / market.rolling(52).var()
    out["idio_volatility"] = np.sqrt(
        (ret.rolling(52).var() - beta**2 * market.rolling(52).var()).clip(lower=0) * 52
    )
    out["amihud"] = (daily.pct_change(fill_method=None).abs() / (daily * d.volume)).resample("W-FRI").mean()
    out["turnover"] = d.volume.resample("W-FRI").sum() / shares
    out["skewness"] = ret.rolling(52).skew()
    out["kurtosis"] = ret.rolling(52).kurt()
    for window in (50, 200):
        ma = daily.rolling(window).mean()
        out[f"above_{window}d"] = daily.gt(ma).where(ma.notna()).resample("W-FRI").last()
    out["high_low"] = (
        (daily.eq(daily.rolling(252).max()).astype(float) - daily.eq(daily.rolling(252).min()))
        .where(daily.rolling(252).count() == 252)
        .resample("W-FRI")
        .last()
    )
    return out
