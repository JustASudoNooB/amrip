"""
Module 1b: portfolio construction / backtest engine.

Given a monthly return matrix, target weights, a rebalance frequency, and a
transaction-cost assumption, produce the portfolio's net monthly return series.

Defensible by construction:
  * Weights normalized, with the adjustment reported (never silently scaled).
  * Weights DRIFT between rebalances; turnover and cost are charged at each
    rebalance (and on the initial purchase). Costs are on from day one, per
    the Data Integrity Charter. A gross-vs-net gap is a finding, not a bug.
"""
from __future__ import annotations
import numpy as np
import pandas as pd

# rebalance frequency -> months between rebalances (returns are monthly)
REBAL_MONTHS = {"M": 1, "Q": 3, "A": 12, "NONE": None}


def normalize_weights(weights: dict[str, float]) -> tuple[dict[str, float], dict]:
    """Scale weights to sum to 1. Returns (normalized, report)."""
    total = float(sum(weights.values()))
    if total <= 0:
        raise ValueError("Weights must sum to a positive number.")
    norm = {k: v / total for k, v in weights.items()}
    report = dict(raw_sum=total, adjusted=abs(total - 1.0) > 1e-9,
                  raw=dict(weights), normalized=norm)
    return norm, report


def backtest(returns: pd.DataFrame, weights: dict[str, float],
             rebalance: str = "Q", cost_bps: float = 10.0) -> dict:
    """
    Run the drift-and-rebalance backtest.

    returns   : monthly returns (T x N), already common-windowed
    weights   : target weights (will be normalized; keys must be columns)
    rebalance : 'M' | 'Q' | 'A' | 'NONE'
    cost_bps  : round-trip cost per unit turnover, in basis points

    Returns dict with net & gross monthly return series, weight path,
    realized turnover, and the normalization report.
    """
    rebalance = rebalance.upper()
    if rebalance not in REBAL_MONTHS:
        raise ValueError(f"rebalance must be one of {list(REBAL_MONTHS)}")
    assets = list(weights.keys())
    missing = [a for a in assets if a not in returns.columns]
    if missing:
        raise KeyError(f"weights reference unavailable assets: {missing}")

    norm, report = normalize_weights(weights)
    R = returns[assets].dropna(how="any").copy()
    if R.empty:
        raise ValueError("No overlapping return history for the chosen assets.")

    target = np.array([norm[a] for a in assets], dtype=float)
    cost = cost_bps / 1e4
    k = REBAL_MONTHS[rebalance]

    w = target.copy()
    gross, net, turn_path, weight_path = [], [], [], []
    # initial purchase cost: buying the full book from cash
    init_turnover = np.abs(target).sum()
    pending_cost = init_turnover * cost

    for i, (dt, row) in enumerate(R.iterrows()):
        r = row.values
        g = float(w @ r)                       # gross period return on start weights
        n = g - pending_cost                   # subtract any cost incurred this period
        gross.append(g); net.append(n)
        turn_path.append(pending_cost / cost if cost > 0 else 0.0)
        weight_path.append(dict(zip(assets, w)))
        pending_cost = 0.0

        # drift weights by realized returns
        grown = w * (1 + r)
        w = grown / grown.sum()

        # rebalance check for NEXT period
        is_rebal = (k is not None) and ((i + 1) % k == 0)
        if is_rebal:
            turnover = np.abs(target - w).sum()
            pending_cost = turnover * cost
            w = target.copy()

    idx = R.index
    out = dict(
        gross=pd.Series(gross, index=idx, name="gross"),
        net=pd.Series(net, index=idx, name="net"),
        turnover=pd.Series(turn_path, index=idx, name="turnover"),
        weights=pd.DataFrame(weight_path, index=idx),
        norm_report=report,
        config=dict(rebalance=rebalance, cost_bps=cost_bps, assets=assets),
    )
    return out


def equal_weight(returns: pd.DataFrame, assets: list[str] | None = None) -> dict[str, float]:
    cols = assets or list(returns.columns)
    return {c: 1.0 / len(cols) for c in cols}


def sixty_forty(returns: pd.DataFrame, equity: str, bond: str) -> dict[str, float]:
    return {equity: 0.6, bond: 0.4}
