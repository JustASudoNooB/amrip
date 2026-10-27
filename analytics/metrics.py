"""
Module 2: portfolio analytics.

All metrics operate on a periodic return series (monthly by default) plus the
periods-per-year for annualization. Definitions are the interview-defensible
ones; where a metric has a known weakness (Sharpe under non-normality) the
higher moments are computed alongside so the weakness can be stated, not hidden.
"""
from __future__ import annotations
import numpy as np
import pandas as pd

PERIODS = {"M": 12, "W": 52, "D": 252}


def _ppy(freq: str) -> int:
    return PERIODS.get(freq.upper(), 12)


def total_return(r: pd.Series) -> float:
    return float((1 + r).prod() - 1)


def cagr(r: pd.Series, freq: str = "M") -> float:
    n_years = len(r) / _ppy(freq)
    if n_years <= 0:
        return np.nan
    return float((1 + r).prod() ** (1 / n_years) - 1)


def ann_return(r: pd.Series, freq: str = "M") -> float:
    """Geometric annualized return (== CAGR for the realized path)."""
    return cagr(r, freq)


def ann_vol(r: pd.Series, freq: str = "M") -> float:
    return float(r.std(ddof=1) * np.sqrt(_ppy(freq)))


def _excess(r: pd.Series, rf_annual: float, freq: str) -> pd.Series:
    rf_period = (1 + rf_annual) ** (1 / _ppy(freq)) - 1
    return r - rf_period


def sharpe(r: pd.Series, rf_annual: float = 0.0, freq: str = "M") -> float:
    ex = _excess(r, rf_annual, freq)
    sd = ex.std(ddof=1)
    if sd == 0:
        return np.nan
    return float(ex.mean() / sd * np.sqrt(_ppy(freq)))


def sortino(r: pd.Series, rf_annual: float = 0.0, freq: str = "M") -> float:
    """Downside deviation in the denominator (only sub-rf returns)."""
    ex = _excess(r, rf_annual, freq)
    downside = ex[ex < 0]
    dd = np.sqrt((downside ** 2).mean()) if len(downside) else 0.0
    if dd == 0:
        return np.nan
    return float(ex.mean() / dd * np.sqrt(_ppy(freq)))


def drawdown_series(r: pd.Series) -> pd.Series:
    wealth = (1 + r).cumprod()
    peak = wealth.cummax()
    return wealth / peak - 1.0


def max_drawdown(r: pd.Series) -> float:
    return float(drawdown_series(r).min())


def calmar(r: pd.Series, freq: str = "M") -> float:
    mdd = abs(max_drawdown(r))
    if mdd == 0:
        return np.nan
    return float(cagr(r, freq) / mdd)


def information_ratio(r: pd.Series, bench: pd.Series, freq: str = "M") -> float:
    """Active return over tracking error vs a benchmark series."""
    aligned = pd.concat([r, bench], axis=1, join="inner").dropna()
    if aligned.empty:
        return np.nan
    active = aligned.iloc[:, 0] - aligned.iloc[:, 1]
    te = active.std(ddof=1)
    if te == 0:
        return np.nan
    return float(active.mean() / te * np.sqrt(_ppy(freq)))


def skew(r: pd.Series) -> float:
    return float(r.skew())


def excess_kurtosis(r: pd.Series) -> float:
    """pandas .kurt() is already excess kurtosis (normal -> 0)."""
    return float(r.kurt())


def recovery_months(r: pd.Series) -> float:
    """Months from the max-drawdown trough back to the prior peak (NaN if unrecovered)."""
    dd = drawdown_series(r)
    trough = dd.idxmin()
    after = dd.loc[trough:]
    recovered = after[after >= -1e-9]
    if recovered.empty:
        return np.nan
    return float((recovered.index[0].to_period("M") - trough.to_period("M")).n)


def summary(r: pd.Series, rf_annual: float = 0.0, freq: str = "M",
            bench: pd.Series | None = None) -> dict:
    out = {
        "Total Return": total_return(r),
        "CAGR": cagr(r, freq),
        "Ann. Return": ann_return(r, freq),
        "Ann. Vol": ann_vol(r, freq),
        "Sharpe": sharpe(r, rf_annual, freq),
        "Sortino": sortino(r, rf_annual, freq),
        "Calmar": calmar(r, freq),
        "Max Drawdown": max_drawdown(r),
        "Recovery (mo)": recovery_months(r),
        "Skew": skew(r),
        "Excess Kurtosis": excess_kurtosis(r),
        "N (periods)": int(len(r)),
    }
    if bench is not None:
        out["Info Ratio"] = information_ratio(r, bench, freq)
    return out


# ---- rolling windows (return DataFrames/Series for plotting/inspection) ----
def rolling_return(r: pd.Series, window: int = 12) -> pd.Series:
    return (1 + r).rolling(window).apply(lambda x: x.prod() - 1, raw=True)


def rolling_vol(r: pd.Series, window: int = 12, freq: str = "M") -> pd.Series:
    return r.rolling(window).std(ddof=1) * np.sqrt(_ppy(freq))


def rolling_sharpe(r: pd.Series, window: int = 12, rf_annual: float = 0.0,
                   freq: str = "M") -> pd.Series:
    ex = _excess(r, rf_annual, freq)
    return (ex.rolling(window).mean() / ex.rolling(window).std(ddof=1)) * np.sqrt(_ppy(freq))
