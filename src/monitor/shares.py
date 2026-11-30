import json

import pandas as pd

from monitor.sources import get, snapshot


def predecessors(ticker):
    ciks = {"GOOGL": [1288776], "AVGO": [1441634, 1649338]}
    output = []
    for cik in ciks.get(ticker, []):
        data = snapshot(
            f"sec-{cik}",
            lambda: get(f"https://data.sec.gov/api/xbrl/companyfacts/CIK{cik:010}.json"),
            lambda b: json.loads(b)["facts"],
        )
        if data:
            for ns in json.loads(data)["facts"].values():
                for tag in ("CommonStockSharesOutstanding", "EntityCommonStockSharesOutstanding"):
                    output.extend(ns.get(tag, {}).get("units", {}).get("shares", []))
    return output


def normalize(rows, splits, adr):
    """Compare alternative split bases only when a split falls between fact and filing."""
    out = []
    last = None
    latest = ""
    for r in sorted(rows, key=lambda r: (r["filed"], r["end"])):
        end, filed = pd.Timestamp(r["end"]), pd.Timestamp(r["filed"])
        if (filed - end).days not in range(161) or r["end"] < latest or r["val"] <= 0:
            continue
        a = r["val"] * splits.loc[splits.index > end].prod() / adr
        b = r["val"] * splits.loc[splits.index > filed].prod() / adr
        if last is not None:
            value = min((a, b), key=lambda x: abs(x / last - 1))
            if not 0.3 <= value / last <= 3:
                continue
        else:
            value = a
        if value > 2e11:
            continue
        latest = r["end"]
        last = value
        out.append(dict(r, val=value))
    return out
