import json

import pandas as pd
import yfinance as yf

from monitor.sources import STATUS, snapshot


def check_caps(panel):
    result = []
    for r in panel[panel.date == panel.date.max()].itertuples():
        name = "quoted-cap-" + r.ticker

        def quote():
            info = yf.Ticker(r.ticker).get_info()
            return json.dumps({"cap": info["marketCap"], "time": info["regularMarketTime"]}).encode()

        raw = snapshot(name, quote, lambda b: float(json.loads(b)["cap"]))
        if raw:
            data = json.loads(raw)
            day = pd.Timestamp(data["time"], unit="s").date()
            gap = float(r.cap / data["cap"] - 1)
            result.append(
                {
                    "ticker": r.ticker,
                    "filing_estimate": r.cap,
                    "quoted_cap": data["cap"],
                    "quote_date": str(day),
                    "difference": gap,
                }
            )
            if abs(gap) > 0.1 or abs((r.date.date() - day).days) > 4:
                STATUS[name]["status"] = "review"
    return result
