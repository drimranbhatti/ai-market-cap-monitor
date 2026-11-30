"""Point-in-time selection of comparable fiscal-year flows and balance-sheet stocks."""

import numpy as np
import pandas as pd

TAGS = {
    "revenue": "RevenueFromContractWithCustomerExcludingAssessedTax Revenues SalesRevenueNet Revenue",
    "cogs": "CostOfRevenue CostOfGoodsAndServicesSold CostOfSales",
    "ebit": "OperatingIncomeLoss ProfitLossFromOperatingActivities",
    "income": "NetIncomeLoss ProfitLoss",
    "assets": "Assets",
    "equity": "StockholdersEquity Equity",
    "current_assets": "AssetsCurrent CurrentAssets",
    "current_liabilities": "LiabilitiesCurrent CurrentLiabilities",
    "retained": "RetainedEarningsAccumulatedDeficit RetainedEarnings",
    "liabilities": "Liabilities",
    "debt_lt": "LongTermDebtNoncurrent LongTermDebt",
    "debt_st": "ShortTermBorrowings ShortTermDebtCurrent",
    "cash": "CashAndCashEquivalentsAtCarryingValue CashAndCashEquivalents",
    "receivables": "AccountsReceivableNetCurrent TradeAndOtherCurrentReceivables",
    "inventory": "InventoryNet Inventories",
    "payables": "AccountsPayableCurrent TradeAndOtherCurrentPayables",
    "capex": "PaymentsToAcquirePropertyPlantAndEquipment PurchaseOfPropertyPlantAndEquipmentClassifiedAsInvestingActivities",
    "depreciation": "DepreciationDepletionAndAmortization DepreciationDepletionAndAmortizationPropertyPlantAndEquipment",
    "rnd": "ResearchAndDevelopmentExpense ResearchAndDevelopmentExpenditure",
    "ocf": "NetCashProvidedByUsedInOperatingActivities CashFlowsFromUsedInOperatingActivities",
    "sga": "SellingGeneralAndAdministrativeExpense",
    "ppe": "PropertyPlantAndEquipmentNet PropertyPlantAndEquipment",
    "tax": "IncomeTaxExpenseBenefit",
    "pretax": "IncomeLossFromContinuingOperationsBeforeIncomeTaxesExtraordinaryItemsNoncontrollingInterest",
    "interest": "InterestExpenseNonOperating InterestExpense",
    "sbc": "ShareBasedCompensation",
}


def selection(rows, dates, annual=False, shares=False):
    nan = pd.Series(np.nan, index=dates)
    if not rows:
        return nan, pd.Series(pd.NaT, index=dates, dtype="datetime64[ns]")
    d = pd.DataFrame(rows)
    d = d[d.form.isin(["10-Q", "10-K", "20-F", "6-K", "40-F"])].copy()
    for key in ("end", "filed"):
        d[key] = pd.to_datetime(d[key])
    if annual:
        d = d[d.form.isin(["10-K", "20-F", "40-F"])]
        if "start" in d:
            duration = d.end - pd.to_datetime(d.start)
            d = d[duration.between(pd.Timedelta(days=345), pd.Timedelta(days=385)) | duration.isna()]
    lag = d.form.map({"10-Q": 45, "10-K": 75}).fillna(0)
    d["known"] = pd.concat(
        [d.filed, d.end + pd.to_timedelta(0 * lag if shares else lag, unit="D")], axis=1
    ).max(axis=1)
    # Ignore comparative facts and later restatements of old periods.
    d = d[(d.filed - d.end).dt.days.between(0, 160)].sort_values(["known", "end"])
    d = d[d.end.eq(d.end.cummax())].drop_duplicates("known", keep="last")
    if d.empty:
        return nan, pd.Series(pd.NaT, index=dates, dtype="datetime64[ns]")
    merged = pd.merge_asof(
        dates.to_frame(index=False, name="date"), d, left_on="date", right_on="known"
    ).set_index("date")
    expiry = np.where(annual | merged.form.isin(["20-F", "40-F"]), 366, 98)
    valid = (merged.index - merged.known).dt.days <= expiry
    return merged.val.where(valid), merged.known.where(valid)


def facts_frame(facts, dates):
    usd = {}
    for ns in facts.values():
        for tag, info in ns.items():
            usd[tag] = info["units"].get("USD", [])
    values, known = {}, {}
    for key, tags in TAGS.items():
        rows = [row for tag in reversed(tags.split()) for row in usd.get(tag, [])]
        values[key], known[key] = selection(rows, dates, annual=True)
    return pd.DataFrame(values), pd.DataFrame(known).max(axis=1)
