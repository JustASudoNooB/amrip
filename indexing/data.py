"""Market data loading, caching and calendar construction."""
from __future__ import annotations

from pathlib import Path

import numpy as np
import pandas as pd

DATA_DIR = Path(__file__).resolve().parent.parent / "data_store" / "index"


def download_prices(universe: dict, start: str, cache: Path | None = None,
                    reference: dict | None = None) -> pd.DataFrame:
    """Download adjusted closes with AMRIP's fetcher (data/prices.py) and cache as CSV.

    Stored as delivered (native currency, native dates); constituents are built from
    these by construct_inputs(). Columns are the config keys, not vendor tickers. A
    ticker that returns nothing is retried with its `fallback`; if that also fails the
    column stays all-NaN so oversight reports it.
    """
    from data.prices import fetch_one

    specs = dict(universe)
    specs.update(reference or {})
    series, used = {}, {}
    for key, spec in specs.items():
        s = fetch_one(key, spec, start=start, end=None)
        used[key] = spec["ticker"]
        if not _has_history(s, start, spec.get("eligible_from")) and spec.get("fallback"):
            print(f"[WARN] {key} ({spec['ticker']}): {len(s)} rows, first "
                  f"{s.index.min().date() if len(s) else 'none'}; trying fallback {spec['fallback']}")
            fb = fetch_one(key, {**spec, "ticker": spec["fallback"]}, start=start, end=None)
            if len(fb) > len(s):
                s, used[key] = fb, spec["fallback"]
                print(f"[WARN] {key}: using fallback {spec['fallback']} ({len(s)} rows). "
                      f"Check the rulebook note on what the fallback series measures.")
        if not s.empty:
            s.index = pd.to_datetime(s.index).tz_localize(None).normalize()
            series[key] = s
    prices = pd.concat(series.values(), axis=1) if series else pd.DataFrame()
    for key in specs:
        if key not in prices.columns:
            prices[key] = np.nan
    prices = prices[list(specs)].sort_index()
    prices.index.name = "date"

    cache = cache or DATA_DIR / "prices.csv"
    cache.parent.mkdir(parents=True, exist_ok=True)
    prices.to_csv(cache)
    pd.Series(used, name="ticker").to_csv(cache.with_name("tickers_used.csv"))
    return prices


def _has_history(s: pd.Series, start: str, eligible_from: str | None = None,
                 max_start_gap_days: int = 45, min_coverage: float = 0.8) -> bool:
    """True if a downloaded series covers the requested window.

    Yahoo sometimes returns a stub (a single recent row) instead of nothing, so an
    empty check alone is not enough to trigger the fallback ticker.
    """
    if s.empty:
        return False
    want_start = pd.Timestamp(eligible_from or start)
    idx = pd.to_datetime(s.index).tz_localize(None)
    if (idx.min() - want_start).days > max_start_gap_days:
        return False
    expected = len(pd.bdate_range(idx.min(), idx.max()))
    return len(idx) >= min_coverage * expected * 0.95   # 0.95: allow exchange holidays


def _lagged(series: pd.Series, index: pd.DatetimeIndex, lag_days: int, limit: int = 5) -> pd.Series:
    """Value known at each date in `index`: the series' last observation at least
    `lag_days` calendar days earlier. Used for US closes, which happen after the NSE close."""
    s = series.dropna()
    s.index = s.index + pd.Timedelta(days=lag_days)
    return s.reindex(s.index.union(index)).ffill(limit=limit).reindex(index)


def construct_inputs(raw: pd.DataFrame, universe: dict, calendar_asset: str) -> pd.DataFrame:
    """Constituent price series in INR on the dates the vendor delivered.

    A constituent with `fx` is converted: price (prior close, `lag_days`) x FX rate
    (prior close). Without the FX column (e.g. synthetic data) the series is used as is.
    """
    out = pd.DataFrame(index=raw.index)
    for key, spec in universe.items():
        fx_key = spec.get("fx")
        if fx_key and fx_key in raw.columns and raw[fx_key].notna().any():
            lag = spec.get("lag_days", 1)
            local = _lagged(raw[key], raw.index, lag)
            fx = _lagged(raw[fx_key], raw.index, lag)
            conv = local * fx
            out[key] = conv.where(raw[calendar_asset].notna())   # only on NSE print days
        else:
            out[key] = raw[key]
    return out


def load_prices(path: Path | None = None) -> pd.DataFrame:
    path = path or DATA_DIR / "prices.csv"
    prices = pd.read_csv(path, index_col=0, parse_dates=True)
    prices.index.name = "date"
    return prices.sort_index()


def load_holidays(path: Path | None = None) -> pd.DatetimeIndex | None:
    path = path or DATA_DIR / "nse_holidays.csv"
    if not Path(path).exists():
        return None
    return pd.DatetimeIndex(pd.read_csv(path, parse_dates=["date"])["date"])


def load_special_sessions(path: Path | None = None) -> pd.DatetimeIndex:
    path = path or DATA_DIR / "nse_special_sessions.csv"
    if not Path(path).exists():
        return pd.DatetimeIndex([])
    return pd.DatetimeIndex(pd.read_csv(path, parse_dates=["date"])["date"])


def build_calendar(prices: pd.DataFrame, calendar_asset: str,
                   holidays: pd.DatetimeIndex | None = None) -> pd.DatetimeIndex:
    """Index business days = weekdays on which the reference asset has a print,
    excluding listed exchange holidays.

    The holiday exclusion matters for Diwali muhurat sessions: the exchange is
    officially closed but vendors often deliver a daily bar for the one-hour session.
    """
    cal = prices[calendar_asset].dropna().index
    cal = cal[cal.dayofweek < 5]
    if holidays is not None:
        cal = cal.difference(holidays)
    return pd.DatetimeIndex(cal)


def align_to_calendar(prices: pd.DataFrame, calendar: pd.DatetimeIndex,
                      max_ffill_days: int) -> tuple[pd.DataFrame, pd.DataFrame]:
    """Reindex to the index calendar, forward-filling short gaps.

    Returns the aligned prices and a boolean mask of which values were filled,
    so the oversight module can report every synthetic price.
    """
    aligned = prices.reindex(calendar)
    filled_mask = aligned.isna()
    aligned = aligned.ffill(limit=max_ffill_days)
    filled_mask &= aligned.notna()
    return aligned, filled_mask


def cash_rate_series(calendar: pd.DatetimeIndex, rate_annual: float,
                     rate_csv: str | None = None) -> pd.Series:
    if rate_csv:
        rates = pd.read_csv(rate_csv, index_col=0, parse_dates=True).iloc[:, 0]
        return rates.reindex(calendar, method="ffill").fillna(rate_annual)
    return pd.Series(rate_annual, index=calendar, name="cash_rate")


def synthetic_prices(assets: list[str], start: str = "2012-01-02",
                     end: str = "2026-09-30", seed: int = 7) -> pd.DataFrame:
    """Correlated GBM paths for TESTING ONLY. Never use outputs for reported numbers."""
    rng = np.random.default_rng(seed)
    dates = pd.bdate_range(start, end)
    vols = {"NIFTY": 0.18, "NDX": 0.22, "GOLD": 0.14, "GSEC": 0.05}
    drifts = {"NIFTY": 0.11, "NDX": 0.14, "GOLD": 0.08, "GSEC": 0.07}
    corr = np.array([[1.0, 0.45, -0.05, 0.10],
                     [0.45, 1.0, 0.00, 0.05],
                     [-0.05, 0.00, 1.0, 0.15],
                     [0.10, 0.05, 0.15, 1.0]])
    n = len(assets)
    corr = corr[:n, :n]
    sig = np.array([vols.get(a, 0.15) for a in assets])
    mu = np.array([drifts.get(a, 0.08) for a in assets])
    dt = 1 / 252
    shocks = rng.multivariate_normal(np.zeros(n), corr, size=len(dates))
    rets = (mu - 0.5 * sig**2) * dt + sig * np.sqrt(dt) * shocks
    prices = 100 * np.exp(np.cumsum(rets, axis=0))
    return pd.DataFrame(prices, index=dates, columns=assets).rename_axis("date")
