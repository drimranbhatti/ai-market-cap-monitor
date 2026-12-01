import io
import json

import pandas as pd

from monitor.sources import get, snapshot


def concentration():
    def load():
        b = get(
            "https://www.ssga.com/library-content/products/fund-data/etfs/us/holdings-daily-us-en-spy.xlsx"
        )
        raw = pd.read_excel(io.BytesIO(b), header=None)
        asof = next(x for x in raw.iloc[:8, 1].dropna().astype(str) if "As of" in x)
        i = raw.index[raw[0].eq("Name")][0]
        d = raw.iloc[i + 1 :].copy()
        d.columns = raw.iloc[i].values
        d["Weight"] = pd.to_numeric(d.Weight, errors="coerce")
        d = d.dropna(subset=["Identifier", "Weight"])
        # CUSIP issuer prefix groups Alphabet share classes and other dual listings.
        weights = d.groupby(d.Identifier.astype(str).str[:6]).Weight.sum()
        return json.dumps(
            {
                "period": str(pd.to_datetime(asof.replace("As of", "").strip()).date()),
                "top5_pct": float(weights.nlargest(5).sum()),
            }
        ).encode()

    b = snapshot("spy-issuer-weights", load, json.loads)
    return json.loads(b) if b else None
