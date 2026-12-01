import io
import json
import time

import pandas as pd

from monitor.sources import SESSION, TODAY, get, snapshot


def energy():
    data = pd.read_excel(
        io.BytesIO(get("https://www.eia.gov/electricity/data/eia861m/xls/sales_revenue.xlsx")),
        sheet_name="Monthly-States",
        header=None,
        skiprows=3,
    )
    year, month = data.iloc[0, :2]
    rows = data[
        (data.iloc[:, 0] == year)
        & (data.iloc[:, 1] == month)
        & data.iloc[:, 2].astype(str).str.match("^[A-Z]{2}$")
        & data.iloc[:, 2].ne("US")
    ]
    sales = pd.to_numeric(rows.iloc[:, 9]).sum()
    revenue = pd.to_numeric(rows.iloc[:, 8]).sum()
    return {
        "period": f"{int(year)}-{int(month):02}",
        "commercial_cents_kwh": 100 * revenue / sales,
        "retail_mwh": float(pd.to_numeric(rows.iloc[:, 21]).sum()),
    }


def commits(repo):
    until = pd.Timestamp(TODAY, tz="UTC")
    since = until - pd.Timedelta(days=7)
    response = SESSION.get(
        f"https://api.github.com/repos/{repo}/commits",
        params={"since": since.isoformat(), "until": until.isoformat(), "per_page": 1},
        timeout=15,
    )
    response.raise_for_status()
    if "last" in response.links:
        from urllib.parse import parse_qs, urlsplit

        return int(parse_qs(urlsplit(response.links["last"]["url"]).query)["page"][0])
    return len(response.json())


def new_models():
    url = "https://huggingface.co/api/models"
    stop = pd.Timestamp(TODAY, tz="UTC") - pd.Timedelta(days=7)
    total = 0
    params = {"limit": 1000, "sort": "createdAt", "direction": -1, "expand": "createdAt"}
    import os

    headers = {"Authorization": f"Bearer {os.environ['HF_TOKEN']}"} if os.getenv("HF_TOKEN") else {}
    for _ in range(80):
        r = SESSION.get(url, params=params, headers=headers, timeout=20)
        r.raise_for_status()
        records = r.json()
        if not records:
            return total
        active = sum(pd.Timestamp(x["createdAt"]) >= stop for x in records)
        total += active
        if active < len(records) or "next" not in r.links:
            return total
        url = r.links["next"]["url"]
        params = {}
        time.sleep(0.25)
    raise ValueError("HF count exceeded bounded pagination")


def collect():
    for name, method in [
        ("github-commits-transformers", lambda: commits("huggingface/transformers")),
        ("github-commits-pytorch", lambda: commits("pytorch/pytorch")),
        ("eia-retail", energy),
        ("hf-new-models", new_models),
    ]:
        snapshot(name, lambda: json.dumps(method()).encode(), json.loads)
