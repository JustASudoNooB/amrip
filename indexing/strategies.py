"""Weighting rules. Each function sees prices only up to and including the signal date."""
from __future__ import annotations

import numpy as np
import pandas as pd

TRADING_DAYS = 252


def _cap_and_renormalise(w: pd.Series, cap: float, max_iter: int = 50) -> pd.Series:
    """Cap any weight at `cap` and spread the excess pro rata over uncapped names."""
    w = w / w.sum()
    if cap * len(w) < 1:                 # cap infeasible for this many assets
        return pd.Series(1 / len(w), index=w.index)
    for _ in range(max_iter):
        over = w > cap + 1e-12
        if not over.any():
            break
        excess = (w[over] - cap).sum()
        w[over] = cap
        free = ~over & (w < cap)
        w[free] += excess * w[free] / w[free].sum()
    return w


def risk_parity_vol_target(history: pd.DataFrame, vol_lookback: int, target_vol: float,
                           max_leverage: float, max_weight: float,
                           short_vol_lookback: int | None = None) -> pd.Series:
    """Inverse-volatility weights, scaled so ex-ante portfolio vol hits the target.

    Steps (rulebook section 4.1):
      1. daily log returns over the last `vol_lookback` days
      2. raw weight_i proportional to 1 / sigma_i, capped at `max_weight`
      3. ex-ante vol = sqrt(w' Sigma w) * sqrt(252); with short_vol_lookback set,
         the larger of the long- and short-window estimates
      4. scale = min(target_vol / ex-ante vol, max_leverage); weights *= scale
    The unallocated remainder (1 - sum of weights) sits in cash; if sum > 1 the
    index borrows at the cash rate.
    """
    rets = np.log(history).diff().iloc[-vol_lookback:]
    eligible = rets.columns[rets.notna().all()]
    if len(eligible) == 0:
        return pd.Series(0.0, index=history.columns)
    rets = rets[eligible]
    sigma = rets.std() * np.sqrt(TRADING_DAYS)
    raw = _cap_and_renormalise(1 / sigma, max_weight)
    cov = rets.cov() * TRADING_DAYS
    ex_ante = float(np.sqrt(raw @ cov @ raw))
    if short_vol_lookback:                       # react fast to rising vol, slowly to falling vol
        short = np.log(history[eligible]).diff().iloc[-short_vol_lookback:].cov() * TRADING_DAYS
        ex_ante = max(ex_ante, float(np.sqrt(raw @ short @ raw)))
    scale = min(target_vol / ex_ante, max_leverage) if ex_ante > 0 else 0.0
    return (raw * scale).reindex(history.columns, fill_value=0.0)


def momentum(history: pd.DataFrame, lookback: int, skip: int, top_n: int,
             absolute_filter: bool = True) -> pd.Series:
    """12-1 momentum: rank on return from t-lookback to t-skip, hold top_n equally."""
    if len(history) <= lookback:
        return pd.Series(0.0, index=history.columns)
    past = history.iloc[-lookback - 1]
    recent = history.iloc[-skip - 1]
    score = (recent / past - 1).dropna()
    picks = score.nlargest(top_n)
    if absolute_filter:
        picks = picks[picks > 0]
    w = pd.Series(0.0, index=history.columns)
    if len(picks):
        w[picks.index] = 1.0 / top_n     # a filtered-out slot stays in cash
    return w


STRATEGIES = {
    "risk_parity_vol_target": risk_parity_vol_target,
    "momentum": momentum,
}
