"""
Module 1a: returns engine.

Turns raw yfinance prices into a clean monthly return matrix in one base
currency:
  1. Base-currency translation via USD/INR (FX is a DOCUMENTED exposure).
  2. Optional constant-maturity bond TR CONSTRUCTION from a yield series.
     Off by default: real US bond ETFs (IEF/TLT/AGG) are used instead. The
     constructor is retained as reusable IP and, in yfinance-only mode, can
     build a synthetic US 10Y bond from the ^TNX yield (US_10Y factor). Indian
     G-Sec has no yfinance source and is a documented gap.
  3. Monthly resampling (month-end), no backfill.
"""
from __future__ import annotations
import numpy as np
import pandas as pd

from config import PRICE_UNIVERSE, RAW_DIR
from utils.window import align_to_common


# ----------------------------------------------------------------------
# Loading
# ----------------------------------------------------------------------
def _read_frame(name: str) -> pd.DataFrame | None:
    pq, csv = RAW_DIR / f"{name}.parquet", RAW_DIR / f"{name}.csv"
    if pq.exists():
        try:
            return pd.read_parquet(pq)
        except Exception:
            pass
    if csv.exists():
        return pd.read_csv(csv, index_col=0, parse_dates=True)
    return None


def load_prices(name: str = "prices") -> pd.DataFrame:
    f = _read_frame(name)
    if f is None:
        raise FileNotFoundError(f"No price data in {RAW_DIR}. Run run_ingest.py first.")
    return f


def load_factor_yield(label: str = "US_10Y", name: str = "market_factors") -> pd.Series | None:
    """Pull a yield factor (in percent) from the market-factor frame."""
    frame = _read_frame(name)
    if frame is None:
        return None
    for col in frame.columns:
        if str(col) == label or str(col).startswith(label):
            s = frame[col].dropna()
            s.name = label
            return s
    return None


# ----------------------------------------------------------------------
# Base-currency translation
# ----------------------------------------------------------------------
def to_base_currency(prices: pd.DataFrame, base: str = "INR",
                     fx_label: str = "USDINR") -> pd.DataFrame:
    """Convert every price column into `base`. USD/INR is INR per USD."""
    base = base.upper()
    if fx_label not in prices.columns:
        raise KeyError(f"{fx_label} (USD/INR) missing; needed for currency translation.")
    usdinr = prices[fx_label].reindex(prices.index).ffill()

    out = {}
    for label, spec in PRICE_UNIVERSE.items():
        if label == fx_label or label not in prices.columns:
            continue
        px, ccy = prices[label], spec["currency"]
        if ccy == base:
            out[label] = px
        elif base == "INR" and ccy == "USD":
            out[label] = px * usdinr
        elif base == "USD" and ccy == "INR":
            out[label] = px / usdinr
        else:
            out[label] = px
    return pd.DataFrame(out).sort_index()


# ----------------------------------------------------------------------
# Constant-maturity bond total return construction (reusable IP)
# ----------------------------------------------------------------------
def _par_modified_duration(y: float, maturity: int = 10) -> float:
    if y <= 1e-9:
        return float(maturity)
    mac = (1 + y) / y * (1 - (1 + y) ** (-maturity))
    return mac / (1 + y)


def build_cmt_bond_tr(yield_pct: pd.Series, maturity: int = 10,
                      label: str = "US_CMT_10Y_TR") -> pd.Series:
    """
    Monthly total-return price index for a constant-maturity par bond from its
    yield (in PERCENT).  monthly TR ~= carry - ModDur * dY
    ASSUMPTIONS (state in interview): par bond, annual coupon = yield;
    convexity omitted (documented); no roll-down beyond carry.
    """
    y = (yield_pct.dropna() / 100.0).sort_index()
    if y.empty:
        return pd.Series(dtype="float64", name=label)
    dy = y.diff()
    dur = y.shift(1).apply(lambda v: _par_modified_duration(v, maturity))
    carry = y.shift(1) / 12.0
    monthly_ret = (carry - dur * dy).dropna()
    idx = (1 + monthly_ret).cumprod()
    idx.name = label
    return idx


# ----------------------------------------------------------------------
# Monthly returns
# ----------------------------------------------------------------------
def monthly_returns(price_frame: pd.DataFrame) -> pd.DataFrame:
    m = price_frame.resample("ME").last()
    return m.pct_change().dropna(how="all")


def build_return_matrix(base: str = "INR", include_cmt_bond: bool = False,
                        cmt_native_ccy: str = "USD", prefer_tr: bool = True) -> pd.DataFrame:
    """
    load -> translate -> (optional) add constructed CMT bond -> monthly returns,
    clipped to the common window (no backfill).

    include_cmt_bond: off by default; real bond ETFs are preferred. When on,
    builds a synthetic constant-maturity bond from the US_10Y (^TNX) factor.
    """
    prices = load_prices()
    base_px = to_base_currency(prices, base=base)

    if include_cmt_bond:
        yser = load_factor_yield("US_10Y")
        if yser is not None and not yser.empty:
            bond_idx = build_cmt_bond_tr(yser).resample("ME").last()
            if base.upper() == "INR" and cmt_native_ccy == "USD" and "USDINR" in prices.columns:
                fx = prices["USDINR"].resample("ME").last().reindex(bond_idx.index).ffill()
                bond_idx = (bond_idx * fx).dropna()
            bond_idx.name = "US_CMT_10Y_TR"
            base_px = base_px.join(bond_idx, how="outer")

    if prefer_tr:
        drop = []
        if {"SP500_TR", "SP500_PR"} <= set(base_px.columns):
            drop.append("SP500_PR")
        if {"NIFTY50_TR", "NIFTY50_PR"} <= set(base_px.columns):
            drop.append("NIFTY50_PR")
        base_px = base_px.drop(columns=drop, errors="ignore")

    rets = monthly_returns(base_px)
    return align_to_common(rets)
