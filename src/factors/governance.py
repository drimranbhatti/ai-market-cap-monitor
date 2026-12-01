"""Financial screens preserve a third state for unknown business revenue."""

import numpy as np


def apply(d, fin, cap, prior):
    shares = d["shares"]
    d["F__issuance_52w"] = shares.pct_change(52, fill_method=None)
    # Per-share-unit splits already neutralized by the underlying cap and close series.
    sga = fin.sga / prior(fin.sga)
    sales = fin.revenue / prior(fin.revenue)
    d["F__cost_stickiness"] = np.log(sga) / np.log(sales.where((sales < 1) & (sales > 0)))
    debt = fin.debt_lt + fin.debt_st
    d["H__asset_debt"] = debt / fin.assets
    d["H__asset_cash"] = fin.cash / fin.assets
    d["H__asset_liquid"] = (fin.cash + fin.receivables) / fin.assets
    assets = d[["H__asset_debt", "H__asset_cash", "H__asset_liquid"]]
    d["H__asset_financial_pass"] = (
        (assets.iloc[:, 0] < 1 / 3) & (assets.iloc[:, 1] < 1 / 3) & (assets.iloc[:, 2] < 0.5)
    ).where(assets.notna().all(axis=1))
    d["H__market_financial_pass"] = ((debt / cap < 1 / 3) & ((fin.cash + fin.receivables) / cap < 0.5)).where(
        debt.notna() & cap.notna() & fin.cash.notna() & fin.receivables.notna()
    )
    return d
