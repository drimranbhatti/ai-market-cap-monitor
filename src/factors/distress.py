import numpy as np


def compute(d, cap, vol):
    debt = d.debt_lt + d.debt_st
    f = d[[]].copy()
    f["debt_assets"] = debt / d.assets
    f["net_debt_ebitda"] = (debt - d.cash) / (d.ebit + d.depreciation)
    f["interest_cover"] = d.ebit / d.interest
    f["cash_assets"] = d.cash / d.assets
    f["current_ratio"] = d.current_assets / d.current_liabilities
    wc = (d.current_assets - d.current_liabilities) / d.assets
    re = d.retained / d.assets
    ea = d.ebit / d.assets
    f["altman_z"] = 1.2 * wc + 1.4 * re + 3.3 * ea + 0.6 * cap / d.liabilities + d.revenue / d.assets
    f["altman_zpp"] = 6.56 * wc + 3.26 * re + 6.72 * ea + 1.05 * d.equity / d.liabilities
    boundary = d.debt_st + 0.5 * d.debt_lt
    asset = cap + boundary
    sigma = vol * cap / asset
    f["distance_default_proxy"] = (np.log(asset / boundary) - 0.5 * sigma**2) / sigma
    return f
