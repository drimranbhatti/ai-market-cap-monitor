import numpy as np
import pandas as pd

from monitor.sources import ROOT, TODAY


def append_new(path, frame, key):
    if frame.empty:
        return
    frame = frame.copy()
    if frame.duplicated(key).any():
        raise ValueError("Duplicate forecast keys")
    if path.exists():
        old = pd.read_csv(path, dtype={c: str for c in key})
        keep = ~pd.MultiIndex.from_frame(frame[key].astype(str)).isin(pd.MultiIndex.from_frame(old[key]))
        frame = frame[keep]
    if len(frame):
        frame.to_csv(path, index=False, mode="a", header=not path.exists())


def record(pred, b):
    folder = ROOT / "data/forecasts"
    path = folder / "forecast_log.csv"
    latest = b.index.max()
    key = ["origin", "target", "model", "horizon"]
    current = pred[pred.origin.eq(latest)].drop(columns=["actual", "scale"]).copy()
    for col in ("origin", "due"):
        current[col] = current[col].dt.strftime("%Y-%m-%d")
    current["issued"] = TODAY
    if (pd.Timestamp(TODAY) - latest).days <= 6:
        append_new(path, current, key)
    if not path.exists():
        return
    scores = []
    for r in pd.read_csv(path).itertuples():
        due = pd.Timestamp(r.due)
        if due not in b.index or not np.isfinite(b.cap.loc[due]):
            continue
        actual = b.cap.loc[due]
        if r.target == "log_return":
            origin_cap = b.cap.get(pd.Timestamp(r.origin), np.nan)
            actual = np.log(actual / origin_cap)
        if r.target == "us_market_share":
            denom = b.get("K__BOGZ1LM883164115Q", pd.Series(dtype=float)).get(due, np.nan)
            actual /= denom * 1e6
        if np.isfinite(actual):
            scores.append(
                dict(
                    origin=r.origin,
                    target=r.target,
                    model=r.model,
                    horizon=r.horizon,
                    scored=TODAY,
                    actual=actual,
                    error=actual - r.point,
                )
            )
    append_new(folder / "realized_scores.csv", pd.DataFrame(scores), key)
