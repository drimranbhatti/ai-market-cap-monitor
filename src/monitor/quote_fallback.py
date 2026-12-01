"""Use Stooq only when price basis can be reconciled against archived Yahoo quotes."""

import io

import pandas as pd

from monitor.sources import STATUS, get, snapshot


def supplement(ticker, previous):
    def parse(raw):
        frame = pd.read_csv(io.BytesIO(raw), parse_dates=["Date"]).set_index("Date")
        frame.columns = frame.columns.str.lower()
        if (
            frame.index.duplicated().any()
            or not frame.index.is_monotonic_increasing
            or frame.close.dropna().empty
        ):
            raise ValueError("Invalid Stooq bars")
        return frame

    raw = snapshot(
        "stooq-" + ticker, lambda: get("https://stooq.com/q/d/l/", s=ticker.lower() + ".us", i="d"), parse
    )
    if raw is None or previous is None:
        return previous
    d = parse(raw)
    ref = previous.close.dropna().tail(10)
    common = d.close.reindex(ref.index)
    ratio = ref / common
    if ratio.count() < 5 or (ratio / ratio.median() - 1).abs().max() > 0.005:
        return previous
    new = d[d.index > ref.index[-1]].copy()
    # Large basis changes could be splits. Require fresh corporate-action metadata.
    if len(new) == 0 or len(new) > 5 or abs(new.close.iloc[0] * ratio.median() / ref.iloc[-1] - 1) > 0.25:
        return previous
    new["close"] *= ratio.median()
    new["volume"] /= ratio.median()
    new["split"] = 1.0
    STATUS["prices-" + ticker]["fallback"] = "Stooq aligned to five or more overlapping closes"
    return pd.concat([previous, new])
