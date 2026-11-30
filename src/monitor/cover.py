"""Recover class-dimensioned cover-page shares omitted from Company Facts."""

import json
import re
import time
import warnings

import pandas as pd
from bs4 import BeautifulSoup, XMLParsedAsHTMLWarning

from monitor.sources import CONFIG, get, snapshot


def extract(data, ticker=None):
    with warnings.catch_warnings():
        warnings.simplefilter("ignore", XMLParsedAsHTMLWarning)
        doc = BeautifulSoup(data, "html.parser")
    rows = {}
    for node in doc.find_all(
        attrs={"name": re.compile("^dei:EntityCommonStockSharesOutstanding$", re.IGNORECASE)}
    ):
        ctx = doc.find(id=node.get("contextref"))
        instant = ctx.find(re.compile(r"(^|:)instant$")) if ctx else None
        if not instant:
            continue
        member = ctx.find(re.compile(r"(^|:)explicitmember$"))
        key = (instant.text, member.text if member else "")
        rows[key] = float(node.get_text(strip=True).replace(",", "")) * 10 ** int(node.get("scale", 0))
    if not rows:
        cover = " ".join(" ".join(doc.stripped_strings).split())[:12000]
        if ticker == "META":
            pairs = re.findall(
                r"([0-9]{1,3}(?:,[0-9]{3}){2,}) shares outstanding as of ([A-Za-z]+ [0-9]{1,2}, [0-9]{4})",
                cover,
                re.IGNORECASE,
            )
            if len(pairs) == 2 and pairs[0][1] == pairs[1][1]:
                return {
                    "end": str(pd.Timestamp(pairs[0][1]).date()),
                    "val": sum(int(n.replace(",", "")) for n, _ in pairs),
                }
        if ticker == "GOOGLE":
            for match in re.finditer(
                r"As of ([A-Za-z]+ [0-9]{1,2}, [0-9]{4})\s*,? there were (.{40,620}?stock outstanding\.)",
                cover,
                re.IGNORECASE,
            ):
                amounts = re.findall(r"[0-9]{1,3}(?:,[0-9]{3}){2,}", match[2])
                if len(amounts) in (2, 3):
                    return {
                        "end": str(pd.Timestamp(match[1]).date()),
                        "val": sum(int(n.replace(",", "")) for n in amounts),
                    }
        if ticker == "TSM":
            match = re.search(
                r"As of ([A-Za-z]+ [0-9]{1,2}, [0-9]{4}), ([0-9,]+) Common Shares.{0,80}were outstanding",
                cover,
                re.IGNORECASE,
            )
            if match:
                return {"end": str(pd.Timestamp(match[1]).date()), "val": int(match[2].replace(",", ""))}
        return None
    day = max(k[0] for k in rows)
    shares = rows.get((day, ""), sum(v for (d, _), v in rows.items() if d == day))
    return {"end": day, "val": shares}


def covers(ticker):
    cik = 1288776 if ticker == "GOOGLE" else CONFIG["firms"][ticker][0]

    def collect():
        info = json.loads(get(f"https://data.sec.gov/submissions/CIK{cik:010}.json"))
        blocks = [info["filings"]["recent"]]
        for older in info["filings"]["files"]:
            if older["filingTo"] >= CONFIG["history_start"]:
                blocks.append(json.loads(get("https://data.sec.gov/submissions/" + older["name"])))
        out = []
        for filings in blocks:
            for row in pd.DataFrame(filings).to_dict("records"):
                if row["form"] not in ("10-Q", "10-K", "20-F") or row["filingDate"] < CONFIG["history_start"]:
                    continue
                acc = row["accessionNumber"].replace("-", "")
                url = f"https://www.sec.gov/Archives/edgar/data/{cik}/{acc}/{row['primaryDocument']}"
                # Compact parsed filing observations retain accession-level provenance.
                obs = extract(get(url), ticker)
                if obs:
                    out.append(dict(obs, filed=row["filingDate"], form=row["form"], accn=acc))
                time.sleep(0.22)
        if not out:
            raise ValueError("No tagged cover pages")
        return json.dumps(out).encode()

    data = snapshot("cover-v2-" + ticker, collect, json.loads)
    return json.loads(data) if data else []
