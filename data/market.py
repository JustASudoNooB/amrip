"""
Market-factor ingestion via yfinance (replaces the FRED/ALFRED macro layer).

Why this is defensible despite dropping true macro data:
  * Every factor is a MARKET PRICE => point-in-time by construction. There is
    no revision and therefore NO vintage/lookahead problem at all. The biggest
    data-integrity risk in the original design simply does not exist here.
  * The cost: no CPI/GDP/PMI. The regime engine becomes MARKET-BASED (VIX,
    term spread, USD, crude, copper, credit stress), which is a recognised
    approach. Documented as a deliberate limitation in the manifest.

Yield indices on Yahoo (^TNX/^IRX/^FVX/^TYX) are sometimes quoted at 10x the
yield. We auto-rescale to percent with a magnitude check.
"""
from __future__ import annotations
import time
import pandas as pd

try:
    import yfinance as yf
except ImportError:
    yf = None

from config import MARKET_FACTORS, RAW_DIR, ANALYSIS_START, ANALYSIS_END


def _require_yf():
    if yf is None:
        raise ImportError("yfinance not installed. Run: pip install -r requirements.txt")


def _rescale_yield(s: pd.Series) -> pd.Series:
    """CBOE yield indices are often 10x the yield (e.g. 42.5 -> 4.25%)."""
    if s.dropna().empty:
        return s
    if s.dropna().median() > 25:  # no plausible Treasury yield is >25%
        return s / 10.0
    return s


def fetch_one(label: str, spec: dict) -> pd.Series:
    _require_yf()
    ticker = spec["ticker"]
    try:
        df = yf.download(ticker, start=ANALYSIS_START, end=ANALYSIS_END,
                         auto_adjust=True, progress=False, threads=False)
        if df is None or df.empty:
            print(f"[WARN] {label} ({ticker}): no data returned.")
            return pd.Series(dtype="float64", name=label)
        col = "Close" if "Close" in df.columns else df.columns[0]
        s = df[col].copy()
        if isinstance(s, pd.DataFrame):
            s = s.iloc[:, 0]
        s.index = pd.to_datetime(s.index)
        s = s.dropna()
        if spec.get("rescale_yield"):
            s = _rescale_yield(s)
        s.name = label
        return s
    except Exception as e:
        print(f"[ERROR] {label} ({ticker}): {e}")
        return pd.Series(dtype="float64", name=label)


def fetch_all(universe: dict | None = None, pause: float = 0.4) -> dict[str, dict]:
    """Returns {label: {'spec', 'series'}}."""
    universe = universe or MARKET_FACTORS
    out: dict[str, dict] = {}
    for label, spec in universe.items():
        print(f"  fetching factor: {label} <- {spec['ticker']}")
        out[label] = dict(spec=spec, series=fetch_one(label, spec))
        time.sleep(pause)
    return out


def factors_frame(factor_map: dict[str, dict]) -> pd.DataFrame:
    cols = {k: v["series"] for k, v in factor_map.items()
            if v["series"] is not None and not v["series"].empty}
    if not cols:
        return pd.DataFrame()
    return pd.concat(cols.values(), axis=1, keys=cols.keys()).sort_index()


def save(factor_map: dict[str, dict], name: str = "market_factors.parquet") -> None:
    frame = factors_frame(factor_map)
    path = RAW_DIR / name
    try:
        frame.to_parquet(path)
        print(f"[INFO] saved market factors -> {path}")
    except Exception:
        frame.to_csv(path.with_suffix(".csv"))
        print(f"[INFO] parquet unavailable, saved CSV at {path.with_suffix('.csv')}")
