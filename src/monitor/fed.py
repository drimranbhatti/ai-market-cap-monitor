"""Market denominator from each dated Federal Reserve Financial Accounts release."""

import io
import json
import re
import time
import zipfile

import pandas as pd
from bs4 import BeautifulSoup

from monitor.sources import RAW, get, snapshot


def domestic_equity():
    def collect():
        root = "https://www.federalreserve.gov/releases/z1/"
        listing = get(root + "release-dates.htm").decode()
        releases = set(re.findall(r"/z1/(20[0-9]{6})/z1_csv_files.zip", listing))
        current = BeautifulSoup(get(root), "html.parser").get_text(" ", strip=True)
        match = re.search(r"Release Date:\s*([A-Za-z]+ \d+, 20\d\d)", current)
        if match:
            releases.add(pd.Timestamp(match[1]).strftime("%Y%m%d"))
        output = []
        for day in sorted(releases):
            record = RAW / "fed-vintages" / (day + ".json")
            if not record.exists():
                record.parent.mkdir(parents=True, exist_ok=True)
                archive = zipfile.ZipFile(io.BytesIO(get(root + day + "/z1_csv_files.zip")))
                obj = {"released": day, "millions": None}
                for path in archive.namelist():
                    if not path.lower().endswith(".csv"):
                        continue
                    with archive.open(path) as part:
                        if b"LM883164115.Q" not in part.readline():
                            continue
                    frame = pd.read_csv(archive.open(path))
                    values = pd.to_numeric(frame["LM883164115.Q"], errors="coerce").dropna()
                    if len(values):
                        obj.update(
                            millions=float(values.iloc[-1]), quarter=str(frame.iloc[values.index[-1], 0])
                        )
                        break
                record.write_text(json.dumps(obj))
                time.sleep(0.15)
            output.append(json.loads(record.read_text()))
        if not any(x["millions"] for x in output):
            raise ValueError("No Federal Reserve denominator")
        return json.dumps(output).encode()

    data = snapshot("fed-equity-vintages", collect, json.loads)
    if not data:
        return pd.Series(dtype=float)
    d = pd.DataFrame(json.loads(data)).dropna(subset=["millions"])
    return pd.Series(d.millions.to_numpy(), index=pd.to_datetime(d.released)).sort_index()
