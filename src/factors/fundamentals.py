"""Use consecutive fiscal-year observations for changes, regardless of filing weekday."""

import numpy as np
import pandas as pd


def prior(s, year):
    table = pd.DataFrame({"value": s, "year": year}).dropna().drop_duplicates("year", keep="first")
    return (year - 1).map(table.set_index("year").value)


def compute(d, cap, year):
    p = lambda s: prior(s, year)
    growth = lambda s: s / p(s) - 1
    avg = lambda s: (s + p(s)) / 2
    f = pd.DataFrame(index=d.index)
    f["revenue_growth"] = growth(d.revenue)
    f["gross_margin"] = 1 - d.cogs / d.revenue
    f["operating_margin"] = d.ebit / d.revenue
    f["net_margin"] = d.income / d.revenue
    f["asset_turnover"] = d.revenue / avg(d.assets)
    f["leverage"] = avg(d.assets) / avg(d.equity)
    f["roa"] = d.income / avg(d.assets)
    f["roe"] = d.income / avg(d.equity)
    f["high_growth"] = f.revenue_growth.gt(0.20).where(f.revenue_growth.notna())
    f["capex_intensity"] = d.capex / d.revenue
    f["capex_excess_growth"] = growth(d.capex) - growth(d.revenue)
    f["rd_intensity"] = d.rnd / d.revenue
    f["depreciation_growth"] = growth(d.depreciation)
    f["cash_conversion"] = d.ocf / d.income
    f["fcf_margin"] = (d.ocf - d.capex) / d.revenue
    return f.replace([np.inf, -np.inf], np.nan)
