import gzip
import json

import numpy as np
import pandas as pd

from factors import adoption, decomposition, macro, risk
from factors.efficiency import efficiency
from monitor import supplements
from monitor.backtest import run_backtest
from monitor.bubble import history
from monitor.checks import check_caps
from monitor.drawdown import probabilities
from monitor.evaluation import leaderboard
from monitor.fed import domestic_equity
from monitor.panel import aggregate, build
from monitor.sources import CONFIG, RAW, ROOT, STATUS, fetch_all


def activity(index):
    d = pd.DataFrame(index=index)
    for name in (
        "github-stars-pytorch",
        "github-stars-transformers",
        "arxiv-papers",
        "hf-downloads-bert",
        "gdelt-volume",
        "gdelt-tone",
        "indeed-us-ai-share",
        "google-trends",
    ):
        s = {}
        for path in sorted((RAW / name).glob("*.gz")):
            obj = json.loads(gzip.decompress(path.read_bytes()))
            s[pd.Timestamp(path.stem)] = obj["value"] if isinstance(obj, dict) else obj
        if s:
            d["L__" + name] = pd.Series(s).reindex(index, method="ffill", tolerance=pd.Timedelta(days=7))
    return d


def update_panel(d):
    for day, g in d.groupby("date"):
        x = g[["assets", "sga", "capex", "rnd"]].copy()
        # Operating expenses = revenue - cost of sales - operating income.
        x["sga"] = g.revenue - g.cogs - g.ebit
        y = g[["revenue", "ebit"]]
        for variable, col in [(False, "M__ccr"), (True, "M__bcc")]:
            d.loc[g.index, col] = efficiency(x, y, variable)
        total = g.groupby("sector").revenue.transform("sum")
        d.loc[g.index, "G__sector_sales_share"] = g.revenue / total
    cols = [k for k in d if "__" in k]
    num = d[cols].astype(float)
    by = num.groupby(d.date)
    clipped = num.clip(by.transform("quantile", q=0.01), by.transform("quantile", q=0.99))
    std = clipped.groupby(d.date).transform("std").replace(0, np.nan)
    z = (clipped - clipped.groupby(d.date).transform("mean")) / std
    pd.concat([d[["date", "ticker", "available_at"]], z], axis=1).to_parquet(
        ROOT / "data/factors/standardized.parquet", index=False
    )
    d.to_parquet(ROOT / "data/factors/firm_weekly.parquet", index=False)
    return d


def research():
    prices, facts, m = fetch_all()
    equity = domestic_equity()
    if not equity.empty:
        m["BOGZ1LM883164115Q"] = equity
    d = update_panel(supplements.panels(build(prices, facts)))
    b = aggregate(d)
    checks = check_caps(d)
    pd.DataFrame(checks).to_csv(ROOT / "data/cap_validation.csv", index=False)
    adoption.collect()
    b = b.join(macro.compute(b.index, m)).join(activity(b.index))
    b = supplements.market(b, d, prices)
    returns = pd.DataFrame(
        {t: np.log(prices[t].close.resample("W-FRI").last()).diff() for t in CONFIG["firms"] if t in prices}
    )
    b["I__pca_first"] = decomposition.pca(returns)
    b = b.join(risk.tail_stats(np.log(b.cap).diff()).add_prefix("J__"))
    decomposition.compute(b, prices).to_parquet(ROOT / "data/factors/french_descriptive.parquet")
    b.to_parquet(ROOT / "data/factors/basket_weekly.parquet")
    (ROOT / "data/sources.json").write_text(json.dumps(STATUS, indent=2))
    info = {"conditional_risk": risk.diagnostics(b, prices), "drawdown": probabilities(b)}
    (ROOT / "data/risk.json").write_text(json.dumps(info, indent=2))
    history(b).to_csv(ROOT / "data/bubble_history.csv")
    contributions = []
    forecasts = run_backtest(b, d, contributions=contributions)
    pd.DataFrame(contributions).to_csv(ROOT / "data/forecasts/contributions.csv", index=False)
    rets = forecasts.copy()
    rets["target"] = "log_return"
    for c in ("point", "q10", "q50", "q90", "actual"):
        rets[c] = np.log(rets[c] / rets.base)
    rets["base"] = 0.0
    for h, grp in rets.groupby("horizon"):
        series = np.log(b.cap).diff(h).diff().abs().expanding().mean()
        rets.loc[grp.index, "scale"] = grp.origin.map(series)
    all_rows = [forecasts, rets]
    if "K__BOGZ1LM883164115Q" in b:
        share = b.copy()
        share["cap"] = b.cap / (1e6 * b.K__BOGZ1LM883164115Q)
        out = run_backtest(share, d, target="us_market_share")
        if not out.empty:
            all_rows.append(out)
    result = pd.concat(all_rows, ignore_index=True)
    result.to_parquet(ROOT / "data/forecasts/backtest.parquet", index=False)
    leaderboard(result).to_csv(ROOT / "data/forecasts/leaderboard.csv", index=False)
    from monitor.explain import ablation

    ablation(b, d, result)
    return result
