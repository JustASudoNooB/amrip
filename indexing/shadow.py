"""Shadow calculation: an independent recomputation of published index levels.

The production engine works in weights (weights drift with returns). This module
works in holdings: units of each constituent plus a cash balance, revalued at
closing prices. It reads only the published files (target weights, rebalance
dates, levels) and raw prices, never the engine's internal state, so a bug in
the weight-drift logic, a wrong rebalance date or an edited output file shows
up as a break.

Fee and cost treatment follow INDEX_RULEBOOK.md sections 5 and 8:
  - the daily fee is deducted pro rata from every holding (units scaled down)
  - on an execution date, cost = kappa * sum |target weight - pre-trade weight|
    and the post-cost NAV is redistributed to target weights
"""
from __future__ import annotations

from pathlib import Path

import numpy as np
import pandas as pd


def _units(weights: np.ndarray, nav: float, prices: np.ndarray) -> np.ndarray:
    with np.errstate(invalid="ignore", divide="ignore"):
        return np.where(weights != 0, weights * nav / prices, 0.0)


def shadow_levels(prices: pd.DataFrame, cash_rate: pd.Series, targets: pd.DataFrame,
                  spec: dict, borrow_spread: float = 0.0) -> pd.DataFrame:
    assets = list(targets.columns)
    exec_dates = targets.index.sort_values()
    base_date = exec_dates[0]
    dates = prices.index[prices.index >= base_date]
    px = prices.loc[dates, assets]
    c = spec["cost_bps"]
    kappa = (np.array([c.get(a, c.get("default", 0.0)) for a in assets], dtype=float) / 1e4
             if isinstance(c, dict) else np.full(len(assets), float(c)) / 1e4)
    fee_pa = spec["fee_bps_pa"] / 1e4

    nav = spec["base_level"]
    w0 = targets.loc[base_date].values.astype(float)
    units = _units(w0, nav, px.iloc[0].values)
    cash = (1 - w0.sum()) * nav
    er = nav
    out = [(base_date, nav, er)]

    for k in range(1, len(dates)):
        t, t_prev = dates[k], dates[k - 1]
        yf = (t - t_prev).days / 365.0
        rc = cash_rate.loc[t_prev] * yf
        p = px.iloc[k].values
        p = np.where(np.isnan(p), px.iloc[k - 1].values, p)   # same zero-return rule as the engine

        nav_prev = nav
        rc_eff = rc + (borrow_spread * yf if cash < 0 else 0.0)   # leverage pays a spread
        cash *= 1 + rc_eff
        gross_nav = float(np.nansum(units * p) + cash)   # zero-unit holdings may have no price yet
        net_nav = gross_nav - fee_pa * yf * nav_prev
        scale = net_nav / gross_nav
        units *= scale
        cash *= scale
        nav = net_nav

        if t in targets.index:
            pre_w = np.nan_to_num(units * p / nav)
            tgt = targets.loc[t].values.astype(float)
            cost = float(kappa @ np.abs(tgt - pre_w))
            nav *= 1 - cost
            units = _units(tgt, nav, p)
            cash = (1 - tgt.sum()) * nav

        er *= nav / nav_prev - rc
        out.append((t, nav, er))

    return pd.DataFrame(out, columns=["date", "TR", "ER"]).set_index("date")


def compare(published: pd.DataFrame, shadow: pd.DataFrame, tol: float = 1e-8) -> pd.DataFrame:
    """Relative difference per day; rows above `tol` are breaks."""
    joined = published[["TR", "ER"]].join(shadow, rsuffix="_shadow", how="outer")
    for col in ("TR", "ER"):
        joined[f"{col}_rel_diff"] = joined[col] / joined[f"{col}_shadow"] - 1
    joined["break"] = (joined[["TR_rel_diff", "ER_rel_diff"]].abs() > tol).any(axis=1) | \
        joined[["TR", "TR_shadow"]].isna().any(axis=1)
    return joined


def run_shadow(code: str, spec: dict, prices: pd.DataFrame, cash_rate: pd.Series,
               out_dir: Path, tol: float = 1e-8, borrow_spread: float = 0.0) -> dict:
    """Recompute from files in out_dir and write <code>_shadow_breaks.csv."""
    levels = pd.read_csv(out_dir / f"{code}_levels.csv", index_col=0, parse_dates=True)
    targets = pd.read_csv(out_dir / f"{code}_target_weights.csv", index_col=0, parse_dates=True)
    shadow = shadow_levels(prices, cash_rate, targets, spec, borrow_spread)
    cmp = compare(levels, shadow, tol)
    breaks = cmp[cmp["break"]]
    breaks.to_csv(out_dir / f"{code}_shadow_breaks.csv")
    return {
        "index": code,
        "days_checked": int(len(cmp)),
        "breaks": int(len(breaks)),
        "first_break": None if breaks.empty else str(breaks.index[0].date()),
        "max_abs_rel_diff": float(cmp[["TR_rel_diff", "ER_rel_diff"]].abs().max().max()),
        "missing_shadow_values": int(cmp["TR_shadow"].isna().sum()),
    }
