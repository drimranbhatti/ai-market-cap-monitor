import numpy as np
import pandas as pd

from factors import (
    distress,
    extra_financials,
    fundamentals,
    governance,
    market,
    quality,
    valuation,
    working_capital,
)
from monitor.cover import covers
from monitor.filings import facts_frame, selection
from monitor.shares import normalize, predecessors
from monitor.sources import CONFIG, ROOT, TODAY


def build(prices, filings):
    dates = pd.date_range(CONFIG["history_start"], TODAY, freq="W-FRI")
    spy = prices["SPY"].close.resample("W-FRI").last()
    panel = []
    for ticker, (_, sector, ratio) in CONFIG["firms"].items():
        d = prices.get(ticker)
        if d is None:
            raise ValueError(f"Missing entire price history for {ticker}")
        facts = filings.get(ticker, {})
        # Yahoo historical close and volume use the most recent split basis.
        # Express each historical filing's shares on that same basis.
        rows = []
        for tag in ("CommonStockSharesOutstanding", "EntityCommonStockSharesOutstanding"):
            for ns in facts.values():
                rows.extend(ns.get(tag, {}).get("units", {}).get("shares", []))
        rows.extend(predecessors(ticker))
        if ticker == "GOOGL":
            rows.extend(covers("GOOGLE"))
        if ticker in ("META", "CRWV", "TSM"):
            rows.extend(covers(ticker))
        splits = d.split[d.split.ne(1)]
        adjusted = normalize(rows, splits, ratio)
        shares, shares_known = selection(adjusted, dates, shares=True)
        close = d.close.resample("W-FRI").last().reindex(dates)
        cap = shares * close
        fin, fin_known = facts_frame(facts, dates)
        # Prior-year ratios are matched on publication year. Two annual filings in
        # one calendar year are conservatively treated as one comparison period.
        year = fin_known.dt.year
        a = market.compute(d, spy, shares).reindex(dates)
        c = fundamentals.compute(fin, cap, year)
        families = {
            "A": a,
            "B": valuation.compute(fin, cap, c.revenue_growth),
            "C": c,
            "D": working_capital.compute(fin, year),
            "E": distress.compute(fin, cap, a.volatility),
            "F": quality.compute(fin, year),
        }
        frame = pd.concat([v.add_prefix(k + "__") for k, v in families.items()], axis=1)
        frame["G__sales_cogs"] = fin.revenue / fin.cogs
        frame["H__debt_cap"] = (fin.debt_st + fin.debt_lt) / cap
        frame["H__cash_receivables_cap"] = (fin.cash + fin.receivables) / cap
        frame["date"] = dates
        frame["available_at"] = pd.concat(
            [shares_known, fin_known, close.dropna().index.to_series().reindex(dates)], axis=1
        ).max(axis=1)
        frame["ticker"] = ticker
        frame["eligible"] = dates >= close.first_valid_index() + pd.Timedelta(
            weeks=CONFIG["min_listing_weeks"] - 1
        )
        frame["cap"] = cap
        frame["sector"] = sector
        frame["revenue"] = fin.revenue
        frame["shares"] = shares / pd.Series(
            [splits.loc[splits.index > day].prod() for day in dates], index=dates
        )
        frame["financial_year"] = year
        frame["price_return_52w"] = close.pct_change(52, fill_method=None)
        lag = lambda series: fundamentals.prior(series, year)
        frame = governance.apply(frame, fin, cap, lag)
        frame["F__issuance_52w"] = shares.pct_change(52, fill_method=None)
        extended = extra_financials.compute(fin, year, lag)
        frame["C__profit_persistence"] = extended.profit_persistence
        frame["E__ohlson_nominal_proxy"] = extended.ohlson_nominal_proxy
        # Structural distance is solved at the current origin; historical folds use the proxy.
        frame["default_barrier"] = fin.debt_st + 0.5 * fin.debt_lt
        for key in (
            "assets",
            "capex",
            "rnd",
            "ebit",
            "sga",
            "cogs",
            "liabilities",
            "current_assets",
            "current_liabilities",
            "net_income",
            "interest",
        ):
            frame[key] = fin["income" if key == "net_income" else key]
        panel.append(frame.reset_index(drop=True))
    out = pd.concat(panel, ignore_index=True).replace([np.inf, -np.inf], np.nan)
    validate(out)
    folder = ROOT / "data/factors"
    folder.mkdir(parents=True, exist_ok=True)
    out.to_parquet(folder / "firm_weekly.parquet", index=False)
    return out


def validate(panel):
    if panel.duplicated(["date", "ticker"]).any() or (panel.available_at > panel.date).any():
        raise ValueError("Duplicate firm-week or future publication")
    if (panel.cap.dropna() <= 0).any():
        raise ValueError("Nonpositive market capitalization")


def aggregate(panel):
    cols = [c for c in panel if "__" in c]
    rows = []
    for day, block in panel.groupby("date"):
        eligible = block[block.eligible]
        obs = eligible.dropna(subset=["cap"])
        row = {"date": day, "eligible": len(eligible), "observed": len(obs), "cap": np.nan}
        if len(obs):
            w = obs.cap.to_numpy()
            row["observed_cap"] = w.sum()
            if len(obs) == len(eligible):
                row["cap"] = w.sum()
            row["A__hhi"] = np.square(w / w.sum()).sum()
            vals = obs[cols].astype(float).to_numpy()
            finite = np.isfinite(vals)
            order = np.argsort(vals, axis=0)
            sw = np.take_along_axis(np.where(finite, w[:, None], 0), order, axis=0)
            sorted_vals = np.take_along_axis(vals, order, axis=0)
            cumul = sw.cumsum(axis=0)

            def quantile(q):
                idx = (cumul >= q * cumul[-1]).argmax(axis=0)
                return sorted_vals[idx, np.arange(len(cols))]

            for key, val, spread in zip(cols, quantile(0.5), quantile(0.75) - quantile(0.25), strict=True):
                row[key] = val
                row[key + "_iqr"] = spread
            for key in ("above_50d", "above_200d", "high_low"):
                row["A__breadth_" + key] = eligible["A__" + key].mean()
            r = obs.revenue.dropna()
            row["G__sales_hhi"] = (r / r.sum()).pow(2).sum()
        rows.append(row)
    result = pd.DataFrame(rows).set_index("date")
    result.to_parquet(ROOT / "data/factors/basket_weekly.parquet")
    return result
