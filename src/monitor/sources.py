"""Dated raw snapshots. A failed refresh can only fall back to a validated local copy."""

from __future__ import annotations

import gzip
import json
import logging
import os
import time
from datetime import date
from pathlib import Path

import pandas as pd
import requests
import yaml

ROOT = Path(__file__).resolve().parents[2]
CONFIG = yaml.safe_load((ROOT / "config/universe.yaml").read_text())
TODAY = date.today().isoformat()
RAW = ROOT / "data/raw"
STATUS: dict[str, dict] = {}
SESSION = requests.Session()
SESSION.headers["User-Agent"] = os.getenv(
    "SEC_USER_AGENT", "AI Market Cap Monitor research (https://imranbhatti.com)"
)
MACRO = [
    "DFF",
    "DGS1MO",
    "DGS3MO",
    "DGS6MO",
    "DGS1",
    "DGS2",
    "DGS3",
    "DGS5",
    "DGS7",
    "DGS10",
    "DGS20",
    "DGS30",
    "T10Y2Y",
    "T10Y3M",
    "DFII10",
    "BAMLH0A0HYM2",
    "BAMLC0A0CM",
    "NFCI",
    "M2SL",
    "VIXCLS",
    "VXNCLS",
    "DTWEXBGS",
    "GDP",
    "BOGZ1LM883164115Q",
]


def get(url: str, **params) -> bytes:
    r = SESSION.get(url, params=params, timeout=(6, 25))
    r.raise_for_status()
    return r.content


def snapshot(name, fetch, validate):
    folder = RAW / name
    folder.mkdir(parents=True, exist_ok=True)
    path = folder / (TODAY + ".gz")
    try:
        if not path.exists():
            data = fetch()
            validate(data)
            temp = path.with_suffix(".tmp")
            temp.write_bytes(gzip.compress(data, mtime=0))
            temp.replace(path)
        data = gzip.decompress(path.read_bytes())
        validate(data)
        STATUS[name] = {"retrieved": TODAY, "status": "ok"}
        return data
    except Exception as exc:
        # Never persist response URLs or request parameters because they can contain keys.
        status_code = getattr(getattr(exc, "response", None), "status_code", None)
        error = {"error": type(exc).__name__}
        if status_code is not None:
            error["http_status"] = status_code
        for old in sorted(folder.glob("*.gz"), reverse=True):
            try:
                data = gzip.decompress(old.read_bytes())
                validate(data)
            except Exception:
                continue
            STATUS[name] = {"retrieved": old.stem, "status": "cached", **error}
            return data
        STATUS[name] = {"retrieved": None, "status": "unavailable", **error}
        return None


def parse_chart(data):
    chart = json.loads(data)["chart"]["result"][0]
    idx = (
        pd.to_datetime(chart["timestamp"], unit="s", utc=True)
        .tz_convert("America/New_York")
        .normalize()
        .tz_localize(None)
    )
    frame = pd.DataFrame(chart["indicators"]["quote"][0], index=idx)
    frame["split"] = 1.0
    for event in chart.get("events", {}).get("splits", {}).values():
        day = pd.Timestamp(event["date"], unit="s", tz="US/Eastern").tz_localize(None).normalize()
        if day in frame.index:
            frame.loc[day, "split"] = event["numerator"] / event["denominator"]
    if chart["meta"]["currency"] != "USD" or frame.close.dropna().empty or (frame.close.dropna() <= 0).any():
        raise ValueError("Invalid USD close")
    return frame


def yahoo_prices(ticker):
    # The chart endpoint is also the underlying Yahoo Finance history source used by yfinance.
    return get(
        f"https://query1.finance.yahoo.com/v8/finance/chart/{ticker}",
        period1=1325376000,
        period2=int(time.time()),
        interval="1d",
        events="splits",
    )


def fetch_all():
    prices, filings, macro = {}, {}, {}
    for ticker in [*CONFIG["firms"], *CONFIG["etfs"]]:
        raw = snapshot("prices-" + ticker, lambda: yahoo_prices(ticker), parse_chart)
        if raw:
            prices[ticker] = parse_chart(raw)
        if STATUS["prices-" + ticker]["status"] != "ok":
            from monitor.quote_fallback import supplement

            merged = supplement(ticker, prices.get(ticker))
            if merged is not None:
                prices[ticker] = merged
        if ticker in CONFIG["firms"]:
            cik = CONFIG["firms"][ticker][0]
            raw = snapshot(
                "sec-" + ticker,
                lambda: get(f"https://data.sec.gov/api/xbrl/companyfacts/CIK{cik:010}.json"),
                lambda b: json.loads(b)["facts"],
            )
            if raw:
                filings[ticker] = json.loads(raw)["facts"]
        time.sleep(0.18)
    for series in MACRO:

        def observations():
            key = os.getenv("FRED_API_KEY")
            if not key:
                raise ValueError("FRED key required for vintage history")
            return get(
                "https://api.stlouisfed.org/fred/series/observations",
                series_id=series,
                api_key=key,
                file_type="json",
                observation_start="2011-01-01",
                realtime_start="1776-07-04",
                realtime_end=TODAY,
                output_type=4,
            )

        raw = snapshot("fred-" + series, observations, lambda b: json.loads(b)["observations"][0])
        if raw:
            obs = pd.DataFrame(json.loads(raw)["observations"])
            obs["available"] = pd.to_datetime(obs[["date", "realtime_start"]].max(axis=1))
            macro[series] = pd.to_numeric(obs.set_index("available").value, errors="coerce").dropna()
    (ROOT / "data/sources.json").write_text(json.dumps(STATUS, indent=2))
    logging.info("Retrieved %d price histories and %d filing histories", len(prices), len(filings))
    return prices, filings, macro
