"""Performance statistics and return attribution."""
from __future__ import annotations

import numpy as np
import pandas as pd

TRADING_DAYS = 252


def performance_stats(level: pd.Series, cash_rate: pd.Series | None = None) -> dict:
    level = level.dropna()
    rets = level.pct_change().dropna()
    years = (level.index[-1] - level.index[0]).days / 365.25
    cagr = (level.iloc[-1] / level.iloc[0]) ** (1 / years) - 1
    vol = rets.std() * np.sqrt(TRADING_DAYS)
    dd = level / level.cummax() - 1
    cash = float(cash_rate.reindex(level.index).mean()) if cash_rate is not None else 0.0
    sharpe = (cagr - cash) / vol if vol > 0 else np.nan
    downside = rets[rets < 0].std() * np.sqrt(TRADING_DAYS)
    return {
        "start": level.index[0].date(),
        "end": level.index[-1].date(),
        "cagr": cagr,
        "vol": vol,
        "sharpe": sharpe,
        "sortino": (cagr - cash) / downside if downside > 0 else np.nan,
        "max_drawdown": dd.min(),
        "calmar": cagr / abs(dd.min()) if dd.min() < 0 else np.nan,
        "worst_day": rets.min(),
        "best_day": rets.max(),
        "pct_positive_months": (level.resample("ME").last().pct_change().dropna() > 0).mean(),
    }


def drawdown(level: pd.Series) -> pd.Series:
    return level / level.cummax() - 1


def rolling_vol(level: pd.Series, window: int = 63) -> pd.Series:
    return level.pct_change().rolling(window).std() * np.sqrt(TRADING_DAYS)


def turnover_stats(rebalances: pd.DataFrame, levels: pd.DataFrame) -> dict:
    live = rebalances[~rebalances["launch"]]
    years = (levels.index[-1] - levels.index[0]).days / 365.25
    return {
        "rebalances": len(live),
        "turnover_pa": live["turnover"].sum() / years,
        "cost_drag_pa": live["cost"].sum() / years,
        "avg_turnover": live["turnover"].mean(),
    }


def attribution_by_year(contributions: pd.DataFrame, level: pd.Series) -> pd.DataFrame:
    """Calendar-year attribution.

    Daily contributions are summed within each year (arithmetic). The gap
    between that sum and the compounded index return is shown explicitly as
    COMPOUNDING so every row reconciles to the reported index return.
    """
    yearly = contributions.groupby(contributions.index.year).sum()
    year_end = level.groupby(level.index.year).last()
    prev = year_end.shift(1)
    prev.iloc[0] = level.iloc[0]
    index_ret = year_end / prev - 1
    yearly["COMPOUNDING"] = index_ret.values - yearly.sum(axis=1).values
    yearly["INDEX"] = index_ret.values
    yearly.index.name = "year"
    return yearly


def realised_vs_target(level: pd.Series, target: float, window: int = 63) -> dict:
    rv = rolling_vol(level, window).dropna()
    return {
        "target_vol": target,
        "mean_realised": rv.mean(),
        "pct_within_2pts": ((rv - target).abs() <= 0.02).mean(),
        "max_realised": rv.max(),
    }
