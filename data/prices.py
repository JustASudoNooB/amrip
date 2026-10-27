"""
Price ingestion via yfinance.

Design choices that matter for defensibility:
  * auto_adjust=True => 'Close' is dividend/split-adjusted (total-return proxy
    for dividend-paying instruments). For raw price indices this is just price.
  * We store each series RAW (its own native dates), never reindexed onto a
    fake calendar and never backfilled. Alignment happens later, explicitly.
  * BTC trades 7 days/week; equities/ETFs do not. Do not assume a shared index.
"""
from __future__ import annotations
import time
import pandas as pd

try:
    import yfinance as yf
except ImportError:  # surfaced clearly at runtime
    yf = None

from config import PRICE_UNIVERSE, ANALYSIS_START, ANALYSIS_END, RAW_DIR


def _require_yf():
    if yf is None:
        raise ImportError("yfinance not installed. Run: pip install -r requirements.txt")


def fetch_one(label: str, spec: dict, start=ANALYSIS_START, end=ANALYSIS_END) -> pd.Series:
    """Fetch a single adjusted-close series. Returns an empty Series on failure."""
    _require_yf()
    ticker = spec["ticker"]
    try:
        df = yf.download(
            ticker, start=start, end=end,
            auto_adjust=True, progress=False, threads=False,
        )
        if df is None or df.empty:
            print(f"[WARN] {label} ({ticker}): no data returned.")
            return pd.Series(dtype="float64", name=label)
        # yfinance may return a single- or multi-index column frame
        col = "Close" if "Close" in df.columns else df.columns[0]
        s = df[col].copy()
        if isinstance(s, pd.DataFrame):
            s = s.iloc[:, 0]
        s.name = label
        s.index = pd.to_datetime(s.index)
        return s.dropna()
    except Exception as e:  # network/ticker errors should not kill the whole run
        print(f"[ERROR] {label} ({ticker}): {e}")
        return pd.Series(dtype="float64", name=label)


def fetch_all(universe: dict | None = None, pause: float = 0.4) -> dict[str, pd.Series]:
    """Fetch every price series. Light pause to be polite to the API."""
    universe = universe or PRICE_UNIVERSE
    out: dict[str, pd.Series] = {}
    for label, spec in universe.items():
        print(f"  fetching price: {label} <- {spec['ticker']}")
        out[label] = fetch_one(label, spec)
        time.sleep(pause)
    return out


def to_frame(series_map: dict[str, pd.Series]) -> pd.DataFrame:
    """Outer-join into one frame on the union of dates. NaNs left as-is."""
    nonempty = {k: v for k, v in series_map.items() if not v.empty}
    if not nonempty:
        return pd.DataFrame()
    return pd.concat(nonempty.values(), axis=1).sort_index()


def save(frame: pd.DataFrame, name: str = "prices.parquet") -> None:
    path = RAW_DIR / name
    try:
        frame.to_parquet(path)
    except Exception:
        # parquet engine optional; fall back to csv so the pipeline never blocks
        frame.to_csv(path.with_suffix(".csv"))
        print(f"[INFO] parquet unavailable, saved CSV at {path.with_suffix('.csv')}")
        return
    print(f"[INFO] saved prices -> {path}")
