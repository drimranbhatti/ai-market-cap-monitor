"""Sum disclosed Form 4 open-market transactions by filing date, in dollars."""

import io
import json
import re
import time
import zipfile

import numpy as np
import pandas as pd

from monitor.sources import CONFIG, RAW, get, snapshot

PAGE = "https://www.sec.gov/data-research/sec-markets-data/insider-transactions-data-sets"


def collect():
    def fetch():
        urls = dict(re.findall(r'href="([^"]*/(20\d\dq[1-4])_form345\.zip)"', get(PAGE).decode(), re.I))
        ids = {v[0]: k for k, v in CONFIG["firms"].items()}
        periods = []
        for path, period in sorted(urls.items()):
            if period < "2012q1":
                continue
            file = RAW / "form4" / (period + ".csv.gz")
            if not file.exists():
                archive = zipfile.ZipFile(io.BytesIO(get("https://www.sec.gov" + path)))

                def read(table, cols):
                    name = next(k for k in archive.namelist() if k.upper().endswith(table + ".TSV"))
                    return pd.read_csv(
                        archive.open(name), sep="\t", usecols=cols, encoding="latin1", low_memory=False
                    )

                sub = read("SUBMISSION", ["ACCESSION_NUMBER", "FILING_DATE", "ISSUERCIK", "DOCUMENT_TYPE"])
                sub = sub[sub.ISSUERCIK.isin(ids) & sub.DOCUMENT_TYPE.eq("4")]
                trans = read(
                    "NONDERIV_TRANS",
                    ["ACCESSION_NUMBER", "TRANS_CODE", "TRANS_SHARES", "TRANS_PRICEPERSHARE"],
                )
                obs = sub.merge(trans[trans.TRANS_CODE.isin(["P", "S"])], on="ACCESSION_NUMBER")
                obs["value"] = (
                    pd.to_numeric(obs.TRANS_SHARES, errors="coerce")
                    * pd.to_numeric(obs.TRANS_PRICEPERSHARE, errors="coerce")
                    * np.where(obs.TRANS_CODE.eq("S"), 1, -1)
                )
                obs["ticker"] = obs.ISSUERCIK.map(ids)
                obs["filed"] = pd.to_datetime(obs.FILING_DATE, format="%d-%b-%Y")
                file.parent.mkdir(exist_ok=True)
                obs.groupby(["filed", "ticker"]).value.sum(min_count=1).reset_index().to_csv(
                    file, index=False
                )
                time.sleep(0.2)
            periods.append(period)
        if not periods:
            raise ValueError("No Form 4 archives")
        return json.dumps(sorted(periods)).encode()

    raw = snapshot("sec-form4-coverage", fetch, json.loads)
    return json.loads(raw) if raw else []


def attach(panel, periods):
    if not periods:
        return panel
    data = pd.concat(
        [pd.read_csv(RAW / "form4" / (p + ".csv.gz"), parse_dates=["filed"]) for p in periods],
        ignore_index=True,
    )
    daily = pd.date_range(panel.date.min() - pd.Timedelta(days=90), panel.date.max(), freq="D")
    covered = daily.to_period("Q").astype(str).str.lower().isin(periods)
    for ticker, g in panel.groupby("ticker"):
        s = (
            data[data.ticker == ticker]
            .groupby("filed")
            .value.sum()
            .reindex(daily, fill_value=0.0)
            .where(covered)
        )
        for n in (30, 90):
            panel.loc[g.index, f"F__insider_sales_{n}d"] = s.rolling(n).sum().reindex(g.date).to_numpy()
    return panel
