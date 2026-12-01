"""Public diagnostics and data coverage that accompany the weekly forecasts."""

import gzip
import json

import numpy as np
import pandas as pd

from factors import activity_sources, contagion, insiders, panel_models, productivity, structure
from factors.extra_financials import merton
from monitor.sources import RAW, ROOT


def panels(d):
    d = insiders.attach(d, insiders.collect())
    d = productivity.malmquist(d)
    annual = panel_models.prepare(d)
    selector = []
    for year in range(2015, d.date.max().year + 1):
        cutoff = pd.Timestamp(f"{year}-01-01")
        fits = panel_models.fit(annual, cutoff)
        if not fits.empty:
            selector.append(fits)
            significant = fits.loc[(fits.fe_p < 0.05) & (fits.target == "forward_return"), "factor"]
            if len(significant):
                mask = d.date.dt.year.eq(year)
                signal = d.loc[mask, significant].astype(float)
                groups = signal.groupby(d.loc[mask, "date"])
                z = (signal - groups.transform("mean")) / groups.transform("std").replace(0, np.nan)
                slopes = (
                    fits.query("target=='forward_return'").set_index("factor").fe_slope.reindex(significant)
                )
                d.loc[mask, "M__panel_forecast_signal"] = (z * np.sign(slopes)).mean(axis=1)
    final = panel_models.fit(annual, d.date.max())
    if len(final):
        selector.append(final)
    if selector:
        pd.concat(selector).to_csv(ROOT / "data/panel_regressions.csv", index=False)
    latest = d[d.date.eq(d.date.max())]
    result = panel_models.distress_probabilities(d)
    result["merton_distance"] = {
        r.ticker: val
        for r in latest.itertuples()
        if np.isfinite(val := merton(r.cap, getattr(r, "A__volatility"), r.default_barrier))
    }
    (ROOT / "data/distress.json").write_text(json.dumps(result, indent=2))
    return d


def market(b, d, prices):
    activity_sources.collect()
    weights = structure.concentration()
    if (
        weights
        and pd.Timestamp(weights["period"]) <= b.index[-1]
        and (b.index[-1] - pd.Timestamp(weights["period"])).days <= 7
    ):
        # Descriptive holding for the report. Retrieval timestamp controls model eligibility.
        (ROOT / "data/concentration.json").write_text(json.dumps(weights, indent=2))
    sector = d.pivot(index="date", columns="ticker", values="cap")
    if "K__BOGZ1LM883164115Q" in b:
        denom = b.K__BOGZ1LM883164115Q * 1e6
        b["A__basket_us_share"] = b.cap / denom
        b["A__top5_us_share"] = (
            sector.apply(lambda row: row.nlargest(5).sum(min_count=5), axis=1).where(b.cap.notna()) / denom
        )
        if "K__GDP" in b:
            b["B__buffett_indicator"] = denom / (b.K__GDP * 1e9)
    for prefix in (
        "github-commits-transformers",
        "github-commits-pytorch",
        "hf-new-models",
        "eia-retail",
        "patentsview",
        "spy-issuer-weights",
    ):
        observations = {}
        for path in (RAW / prefix).glob("*.gz"):
            item = json.loads(gzip.decompress(path.read_bytes()))
            observations[pd.Timestamp(path.stem)] = item if isinstance(item, dict) else {"value": item}
        if observations:
            frame = (
                pd.DataFrame.from_dict(observations, orient="index")
                .drop(columns="period", errors="ignore")
                .sort_index()
            )
            for col in frame:
                family = "A" if prefix.startswith("spy") else "L"
                b[f"{family}__{prefix}_{col}"] = frame[col].reindex(
                    b.index, method="ffill", tolerance=pd.Timedelta(days=7)
                )
    for sec in ("semiconductors", "software"):
        cap = d[d.sector == sec].pivot(index="date", columns="ticker", values="cap")
        b[f"G__{sec}_hhi"] = cap.div(cap.sum(axis=1), axis=0).pow(2).sum(axis=1, min_count=1)
    for screen in ("asset", "market"):
        key = f"H__{screen}_financial_pass"
        wide = d.pivot(index="date", columns="ticker", values=key).astype(float)
        b[key + "_fraction"] = wide.mean(axis=1)
        for passed in (0, 1):
            w = sector.where(wide.eq(passed)).shift()
            returns = pd.DataFrame(
                {
                    t: prices[t].close.resample("W-FRI").last().pct_change(fill_method=None)
                    for t in w
                    if t in prices
                }
            )
            b[f"H__{screen}_{'pass' if passed else 'fail'}_return"] = (w * returns).sum(
                axis=1, min_count=1
            ) / w.where(returns.notna()).sum(axis=1, min_count=1)
    if "L__google-trends" in b:
        b["L__hype_gap"] = b["L__google-trends"].pct_change(52, fill_method=None) - b.C__revenue_growth
    diagnostics = contagion.compute(b, prices)
    (ROOT / "data/market_risk.json").write_text(json.dumps(diagnostics, indent=2))
    return b
