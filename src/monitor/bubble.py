import numpy as np
import pandas as pd

from factors.risk import lppls

DESCRIPTIONS = {
    "Valuation": "A high price-to-sales percentile means investors pay more per dollar of sales than in earlier weeks.",
    "Concentration": "A high historical percentile means the basket is increasingly concentrated in fewer company weights.",
    "Momentum and breadth": "Rapid price gains alongside widespread participation raise this component.",
    "LPPLS confidence": "This is the fraction of trailing windows that meet the specified accelerating-price fit conditions.",
    "Credit and rates": "Tight high-yield spreads and low real rates indicate easier financing.",
    "Search and news": "This component tracks unusual search interest and unusually positive AI news coverage.",
    "Capital spending": "A high percentile means capital spending growth is outpacing revenue growth relative to history.",
}


def percentile(s):
    return s.rolling(260, min_periods=52).rank(pct=True) * 100


def history(b):
    out = pd.DataFrame(index=b.index, columns=DESCRIPTIONS, dtype=float)
    out["Valuation"] = percentile(b.B__price_sales)
    out["Concentration"] = percentile(b.A__hhi)
    out["Momentum and breadth"] = (percentile(b.A__momentum_13w) + 100 * b.A__breadth_above_200d) / 2
    logs = np.log(b.cap).to_numpy()
    out["LPPLS confidence"] = [
        100 * lppls(logs[max(0, i - 64) : i + 1]) if np.isfinite(logs[i]) else np.nan for i in range(len(b))
    ]
    if {"K__BAMLH0A0HYM2", "K__DFII10"} <= set(b):
        out["Credit and rates"] = 100 - (percentile(b.K__BAMLH0A0HYM2) + percentile(b.K__DFII10)) / 2
    out["Capital spending"] = percentile(b.C__capex_excess_growth)
    out["available_components"] = out.notna().sum(axis=1)
    out["partial_score"] = out[list(DESCRIPTIONS)].mean(axis=1).where(out.available_components >= 4)
    out["full_score"] = out[list(DESCRIPTIONS)].mean(axis=1, skipna=False)
    return out
