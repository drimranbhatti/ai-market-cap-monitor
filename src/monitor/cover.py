"""Recover class-dimensioned cover-page shares omitted from Company Facts."""
import json
import re
import time
import warnings

from bs4 import BeautifulSoup, XMLParsedAsHTMLWarning
import pandas as pd

from monitor.sources import CONFIG, get, snapshot


def extract(data):
    with warnings.catch_warnings():
        warnings.simplefilter("ignore", XMLParsedAsHTMLWarning)
        doc = BeautifulSoup(data, "html.parser")
    rows = {}
    for node in doc.find_all(attrs={"name": re.compile("^dei:EntityCommonStockSharesOutstanding$", re.I)}):
        ctx = doc.find(id=node.get("contextref"))
        instant = ctx.find(re.compile(r"(^|:)instant$")) if ctx else None
        if not instant:
            continue
        member = ctx.find(re.compile(r"(^|:)explicitmember$"))
        key = (instant.text, member.text if member else "")
        rows[key] = float(node.get_text(strip=True).replace(",", "")) * 10 ** int(node.get("scale", 0))
    if not rows:
        return None
    day = max(k[0] for k in rows)
    shares = rows.get((day, ""), sum(v for (d, _), v in rows.items() if d == day))
    return {"end": day, "val": shares}


def covers(ticker):
    cik = CONFIG["firms"][ticker][0]
    def collect():
        info = json.loads(get(f"https://data.sec.gov/submissions/CIK{cik:010}.json"))
        blocks = [info["filings"]["recent"]]
        for older in info["filings"]["files"]:
            if older["filingTo"] >= CONFIG["history_start"]:
                blocks.append(json.loads(get("https://data.sec.gov/submissions/" + older["name"])))
        out = []
        for filings in blocks:
            for row in pd.DataFrame(filings).to_dict("records"):
                if row["form"] not in ("10-Q", "10-K") or row["filingDate"] < CONFIG["history_start"]:
                    continue
                acc = row["accessionNumber"].replace("-", "")
                url = f"https://www.sec.gov/Archives/edgar/data/{cik}/{acc}/{row['primaryDocument']}"
                # Compact parsed filing observations retain accession-level provenance.
                obs = extract(get(url))
                if obs:
                    out.append(dict(obs, filed=row["filingDate"], form=row["form"], accn=acc))
                time.sleep(.22)
        if not out:
            raise ValueError("No tagged cover pages")
        return json.dumps(out).encode()
    data = snapshot("cover-" + ticker, collect, json.loads)
    return json.loads(data) if data else []
