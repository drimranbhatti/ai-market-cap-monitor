"""Record service snapshots on retrieval day. Never back-date mutable API counters."""

import io
import json
import os
import xml.etree.ElementTree as ET

import pandas as pd

from monitor.sources import TODAY, get, snapshot


def hf_downloads():
    import os

    from monitor.sources import SESSION

    headers = {"Authorization": f"Bearer {os.environ['HF_TOKEN']}"} if os.getenv("HF_TOKEN") else {}
    response = SESSION.get(
        "https://huggingface.co/api/models/google-bert/bert-base-uncased", headers=headers, timeout=(6, 20)
    )
    response.raise_for_status()
    return response.json()["downloads"]


def require_gdelt(value):
    if value is None:
        raise ValueError("GDELT returned an empty timeline")
    return value


def collect():
    day = pd.Timestamp(TODAY)
    start = (day - pd.Timedelta(days=7)).strftime("%Y%m%d")
    end = day.strftime("%Y%m%d")

    def github(repo):
        return json.loads(get("https://api.github.com/repos/" + repo))["stargazers_count"]

    def papers():
        query = f"(cat:cs.AI OR cat:cs.LG OR cat:cs.CL) AND submittedDate:[{start}0000 TO {end}0000]"
        root = ET.fromstring(get("https://export.arxiv.org/api/query", search_query=query, max_results=1))
        return int(root.findtext("{http://a9.com/-/spec/opensearch/1.1/}totalResults"))

    def indeed():
        raw = get("https://raw.githubusercontent.com/hiring-lab/ai-tracker/main/AI_posting.csv")
        us = pd.read_csv(io.BytesIO(raw)).query("jobcountry == 'US'").sort_values("date").iloc[-1]
        return {"value": float(us.AI_share_postings), "period": us.date}

    def gdelt(mode):
        payload = json.loads(
            get(
                "https://api.gdeltproject.org/api/v2/doc/doc",
                query='"artificial intelligence" OR "machine learning"',
                mode=mode,
                format="json",
                timespan="7d",
            )
        )
        timeline = payload.get("timeline") or []
        if not timeline:
            return None
        data = timeline[0].get("data") or []
        if not data:
            return None
        return sum(r["value"] for r in data) / len(data)

    def trends():
        from pytrends.request import TrendReq

        tr = TrendReq(timeout=(5, 10))
        tr.build_payload(["AI stocks", "AI bubble"], timeframe="now 7-d")
        return tr.interest_over_time()[["AI stocks", "AI bubble"]].mean().mean()

    def patents():
        key = os.environ["PATENTSVIEW_API_KEY"]
        from monitor.sources import SESSION

        q = {
            "_and": [
                {"_gte": {"patent_date": str(day.date() - pd.Timedelta(days=7))}},
                {"_begins": {"cpc_current.cpc_group_id": "G06N"}},
            ]
        }
        r = SESSION.get(
            "https://search.patentsview.org/api/v1/patent/",
            params={"q": json.dumps(q), "o": '{"size":1}'},
            headers={"X-Api-Key": key},
            timeout=15,
        )
        r.raise_for_status()
        return r.json()["total_hits"]

    methods = {
        "github-stars-transformers": lambda: github("huggingface/transformers"),
        "github-stars-pytorch": lambda: github("pytorch/pytorch"),
        "hf-downloads-bert": lambda: hf_downloads(),
        "arxiv-papers": papers,
        "indeed-us-ai-share": indeed,
        "gdelt-volume": lambda: require_gdelt(gdelt("timelinevol")),
        "gdelt-tone": lambda: require_gdelt(gdelt("timelinetone")),
        "google-trends": trends,
        "patentsview": patents,
    }
    for name, fn in methods.items():
        snapshot(name, lambda: json.dumps(fn()).encode(), json.loads)
