import io
import re
import zipfile

import numpy as np
import pandas as pd

from monitor.sources import get, snapshot


def french(name):
    def parse(b):
        archive = zipfile.ZipFile(io.BytesIO(b))
        txt = archive.read(archive.namelist()[0]).decode("latin1")
        rows = [line for line in txt.splitlines() if re.match(r"^\s*\d{8},", line)]
        d = pd.read_csv(io.StringIO("\n".join(rows)), header=None, index_col=0)
        d.index = pd.to_datetime(d.index.astype(str))
        d.columns = ["Mkt_RF", "SMB", "HML", "RMW", "CMA", "RF"] if len(d.columns) == 6 else ["Mom"]
        return (1 + d.replace([-99.99, -999], np.nan) / 100).resample("W-FRI").prod(min_count=1) - 1

    raw = snapshot(
        "french-" + name,
        lambda: get("https://mba.tuck.dartmouth.edu/pages/faculty/ken.french/ftp/" + name + "_CSV.zip"),
        parse,
    )
    return parse(raw) if raw else pd.DataFrame()


def compute(basket, prices):
    idx = basket.index
    factors = french("F-F_Research_Data_5_Factors_2x3_daily").join(
        french("F-F_Momentum_Factor_daily"), how="outer"
    )
    res = pd.DataFrame(index=idx)
    if {"Mkt_RF", "Mom", "RF"} <= set(factors):
        f = factors.reindex(idx)
        x = f.drop(columns="RF")
        y = basket.cap.pct_change(fill_method=None) - f.RF
        fits = []
        for i in range(len(y)):
            reg = x.iloc[max(0, i - 103) : i + 1].copy()
            reg["response"] = y.reindex(reg.index)
            reg = reg.dropna()
            if len(reg) < 78:
                fits.append([np.nan] * (x.shape[1] + 1))
            else:
                fits.append(
                    np.linalg.lstsq(
                        np.column_stack([np.ones(len(reg)), reg[x.columns]]), reg.response, rcond=None
                    )[0]
                )
        # French files are revisable. These reconstructions are descriptive only.
        res = pd.DataFrame(fits, index=idx, columns=["alpha", *x.columns])
        res["crowding"] = (res.alpha.diff(13) < 0) & (res.Mom.diff(13) > 0)
    return res.add_prefix("I__")


def pca(returns):
    out = []
    for i in range(len(returns)):
        window = returns.iloc[max(0, i - 51) : i + 1].dropna(axis=1)
        if len(window) < 52 or window.shape[1] < 2:
            out.append(np.nan)
        else:
            eig = np.linalg.eigvalsh(window.cov())
            out.append(eig[-1] / eig.sum())
    return pd.Series(out, index=returns.index)
