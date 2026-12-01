"""Annual firm panel fits use outcome dates to enforce an explicit training embargo."""

import numpy as np
import pandas as pd
from linearmodels.panel import PanelOLS, RandomEffects
from scipy.stats import chi2
from sklearn.ensemble import HistGradientBoostingClassifier
from sklearn.impute import SimpleImputer
from sklearn.pipeline import make_pipeline

FACTORS = [
    "A__volatility",
    "B__price_sales",
    "C__operating_margin",
    "D__ccc",
    "E__cash_assets",
    "F__sloan_accruals",
    "G__sales_cogs",
    "H__debt_cap",
]


def prepare(d):
    result = []
    for ticker, g in d.sort_values("date").groupby("ticker"):
        g = g.set_index("date").copy()
        g["forward_return"] = g["price_return_52w"].shift(-52)
        g["forward_valuation"] = np.log(g.B__price_sales.shift(-52) / g.B__price_sales)
        g["outcome_date"] = g.index + pd.Timedelta(weeks=52)
        # Anchor observations to the last calendar Friday of each completed year.
        anchor = (g.index + pd.Timedelta(weeks=1)).year != g.index.year
        result.append(g[anchor & g.eligible])
    return pd.concat(result).reset_index()


def fit(annual, cutoff):
    mature = annual[annual.outcome_date <= cutoff]
    records = []
    for factor in FACTORS:
        for target in ("forward_return", "forward_valuation"):
            block = mature[["ticker", "date", target, factor]].replace([np.inf, -np.inf], np.nan).dropna()
            if len(block) < 30 or block.ticker.nunique() < 5:
                continue
            block = block.set_index(["ticker", "date"])
            x = block[[factor]].assign(const=1.0)
            if x[factor].std() < 1e-10:
                continue
            try:
                fe = PanelOLS(block[target], x, entity_effects=True, drop_absorbed=True).fit(
                    cov_type="clustered", cluster_entity=True
                )
                re = RandomEffects(block[target], x).fit(cov_type="clustered", cluster_entity=True)
                variance = fe.cov.loc[factor, factor] - re.cov.loc[factor, factor]
                diff = fe.params[factor] - re.params[factor]
                hausman = chi2.sf(diff**2 / variance, 1) if variance > 0 else np.nan
                records.append(
                    dict(
                        as_of=cutoff.date(),
                        target=target,
                        factor=factor,
                        n=len(x),
                        entities=block.index.levels[0].size,
                        fe_slope=fe.params[factor],
                        fe_p=fe.pvalues[factor],
                        re_slope=re.params[factor],
                        re_p=re.pvalues[factor],
                        hausman_p=hausman,
                    )
                )
            except (ValueError, np.linalg.LinAlgError, ZeroDivisionError):
                continue
    return pd.DataFrame(records)


def distress_probabilities(d):
    # Match the author's distress-onset definition at consecutive distinct annual filings.
    obs = (
        d.sort_values("date")
        .drop_duplicates(["ticker", "financial_year"], keep="first")
        .dropna(subset=["financial_year"])
        .copy()
    )
    us = obs[~obs.ticker.isin(["ASML", "ARM", "TSM"])].copy()
    by = us.sort_values(["ticker", "date"]).groupby("ticker")
    next_cover = by["E__interest_cover"].shift(-1)
    us["label_date"] = by.date.shift(-1)
    us["onset"] = (next_cover < 1).where(
        next_cover.notna()
        & us.E__interest_cover.ge(1)
        & by.financial_year.shift(-1).eq(us.financial_year + 1)
    )
    train = us.dropna(subset=["onset"])
    latest = d[d.date == d.date.max()]
    cols = [
        "E__interest_cover",
        "E__debt_assets",
        "E__current_ratio",
        "C__roa",
        "E__cash_assets",
        "C__operating_margin",
    ]
    if len(train) < 30 or train.onset.nunique() < 2:
        return {
            "observations": len(train),
            "events": int(train.onset.sum()),
            "status": "insufficient labeled US distress onsets",
        }
    clf = make_pipeline(
        SimpleImputer(),
        HistGradientBoostingClassifier(
            max_iter=100, learning_rate=0.05, min_samples_leaf=5, l2_regularization=1, random_state=42
        ),
    )
    clf.fit(train[cols], train.onset.astype(int))
    eligible = latest[latest.E__interest_cover.ge(1) & ~latest.ticker.isin(["ASML", "ARM", "TSM"])]
    return {
        "observations": len(train),
        "events": int(train.onset.sum()),
        "probabilities": dict(zip(eligible.ticker, clf.predict_proba(eligible[cols])[:, 1])),
    }
