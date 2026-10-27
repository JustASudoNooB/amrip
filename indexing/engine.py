"""Index calculation agent.

Implements the level formula in docs/INDEX_RULEBOOK.md section 5. The calculation is
done in weight form: between rebalances weights drift with prices, and on each
rebalance (execution) date the index trades back to target at the close,
paying a turnover-based cost.

Daily identity (checked in tests):
    index return = sum(asset contributions) + cash + fee + cost
"""
from __future__ import annotations

from dataclasses import dataclass, field

import numpy as np
import pandas as pd

from .strategies import STRATEGIES


@dataclass
class IndexResult:
    code: str
    name: str
    levels: pd.DataFrame          # columns: TR (total return), ER (excess return over cash)
    weights: pd.DataFrame         # end-of-day weights (assets + CASH), after any rebalance
    contributions: pd.DataFrame   # daily return contributions: assets, CASH, FEE, COST
    rebalances: pd.DataFrame      # one row per execution: signal date, turnover, cost
    targets: pd.DataFrame         # target weights by execution date
    spec: dict = field(default_factory=dict)


def rebalance_schedule(calendar: pd.DatetimeIndex, frequency: str, lag: int,
                       warmup: int) -> list[tuple[pd.Timestamp, pd.Timestamp]]:
    """(signal date, execution date) pairs.

    Signal date = first index business day of each period. Execution date =
    `lag` index business days later, so a weight never uses a price from the
    day it trades (no look-ahead).
    """
    s = pd.Series(calendar, index=calendar)
    if frequency == "monthly":
        firsts = s.groupby([calendar.year, calendar.month]).first()
    elif frequency == "quarterly":
        firsts = s.groupby([calendar.year, calendar.quarter]).first()
    else:
        raise ValueError(f"unknown rebalance frequency: {frequency}")
    pos = {d: i for i, d in enumerate(calendar)}
    out = []
    for sig in firsts.values:
        i = pos[pd.Timestamp(sig)]
        if i < warmup or i + lag >= len(calendar):
            continue
        out.append((pd.Timestamp(sig), calendar[i + lag]))
    return out


def _warmup(params: dict) -> int:
    if "vol_lookback" in params:
        return params["vol_lookback"] + 1
    if "lookback" in params:
        return params["lookback"] + 1
    return 1


def cost_vector(spec: dict, assets: list[str]) -> np.ndarray:
    """Rebalance cost per unit of one-way turnover, per constituent (rulebook section 8)."""
    c = spec["cost_bps"]
    if isinstance(c, dict):
        return np.array([c.get(a, c.get("default", 0.0)) for a in assets], dtype=float) / 1e4
    return np.full(len(assets), float(c)) / 1e4


def ex_ante_vol(logret: np.ndarray, i: int, weights: np.ndarray, windows: list[int]) -> float:
    """Annualised ex-ante volatility of `weights`, the maximum over the look-back windows
    ending at row i (inclusive). Only constituents with non-zero weight are used."""
    held = weights != 0
    if not held.any():
        return 0.0
    vols = []
    for L in windows:
        if i - L + 1 < 1:
            continue
        window = logret[i - L + 1:i + 1][:, held]
        window = window[~np.isnan(window).any(axis=1)]
        if len(window) < 10:
            continue
        cov = np.cov(window, rowvar=False) * 252
        w = weights[held]
        vols.append(float(np.sqrt(max(w @ np.atleast_2d(cov) @ w, 0.0))))
    return max(vols) if vols else 0.0


def calculate_index(code: str, spec: dict, prices: pd.DataFrame,
                    cash_rate: pd.Series, borrow_spread: float = 0.0) -> IndexResult:
    """Daily index calculation.

    borrow_spread: annual spread over the cash rate paid on negative cash (leverage).
    spec["vol_control"] (optional): {"band": b}. Each day the ex-ante volatility of the
    current composition is re-estimated; if the exposure that would hit the target
    differs from the current exposure by more than b (relative), the index trades to
    it at the next close. Monthly rebalances are unaffected.
    """
    assets = spec["assets"]
    px = prices[assets]
    calendar = px.index
    rule = STRATEGIES[spec["strategy"]]
    params = spec["params"]

    schedule = rebalance_schedule(calendar, spec["rebalance"], spec["execution_lag"],
                                  _warmup(params))
    if not schedule:
        raise ValueError(f"{code}: not enough history for a first rebalance")

    targets = {}
    for sig, exe in schedule:
        targets[exe] = (sig, rule(px.loc[:sig], **params), "monthly")

    base_date = schedule[0][1]
    dates = calendar[calendar >= base_date]
    rets = px.pct_change().loc[dates].fillna(0.0)    # gaps beyond ffill limit -> 0, flagged by oversight

    vc = spec.get("vol_control")
    if vc:
        logret_full = np.log(px).diff().values
        pos_full = {d: i for i, d in enumerate(calendar)}
        windows = [params["vol_lookback"]] + ([params["short_vol_lookback"]]
                                              if params.get("short_vol_lookback") else [])

    costs = cost_vector(spec, assets)
    fee_pa = spec["fee_bps_pa"] / 1e4

    tr = np.empty(len(dates))
    er = np.empty(len(dates))
    w_hist = np.empty((len(dates), len(assets) + 1))
    contrib = np.zeros((len(dates), len(assets) + 3))
    reb_rows = []
    executed = {}

    sig0, w0, _ = targets[base_date]
    w = w0.values.astype(float)
    wc = 1.0 - w.sum()
    tr[0] = er[0] = spec["base_level"]
    w_hist[0] = np.append(w, wc)
    executed[base_date] = w0
    reb_rows.append({"exec_date": base_date, "signal_date": sig0, "kind": "launch",
                     "turnover": float(np.abs(w).sum()), "cost": 0.0, "launch": True})
    pending = None                                    # vol-control trade scheduled for the next day

    for k in range(1, len(dates)):
        t, t_prev = dates[k], dates[k - 1]
        yf = (t - t_prev).days / 365.0                  # ACT/365 accrual fraction
        r = rets.iloc[k].values
        rc = cash_rate.loc[t_prev] * yf
        rc_eff = rc + (borrow_spread * yf if wc < 0 else 0.0)
        fee = fee_pa * yf

        asset_c = w * r
        cash_c = wc * rc_eff
        gross = asset_c.sum() + cash_c
        day_ret = gross - fee
        cost_c = 0.0

        # drift weights to today's close (fee scales every holding equally)
        w = w * (1 + r) / (1 + gross)
        wc = wc * (1 + rc_eff) / (1 + gross)

        trade = None
        if t in targets:
            sig, tgt, kind = targets[t]
            trade = (sig, tgt.values.astype(float), kind)
        elif pending is not None:
            trade = pending
        pending = None

        if trade is not None:
            sig, new_w, kind = trade
            diff = np.abs(new_w - w)
            cost = float(costs @ diff)
            cost_c = -cost * (1 + day_ret)
            reb_rows.append({"exec_date": t, "signal_date": sig, "kind": kind,
                             "turnover": float(diff.sum()), "cost": cost, "launch": False})
            executed[t] = pd.Series(new_w, index=assets)
            w = new_w
            wc = 1.0 - w.sum()

        # vol-control check on today's close, traded tomorrow unless a monthly rebalance is due
        if vc and k + 1 < len(dates) and dates[k + 1] not in targets:
            exposure = w.sum()
            if exposure > 0:
                rel = w / exposure
                vol = ex_ante_vol(logret_full, pos_full[t], rel, windows)
                if vol > 0:
                    new_exp = min(params["target_vol"] / vol, params["max_leverage"])
                    if abs(new_exp / exposure - 1) > vc["band"]:
                        pending = (t, rel * new_exp, "vol_control")

        total = day_ret + cost_c
        tr[k] = tr[k - 1] * (1 + total)
        er[k] = er[k - 1] * (1 + total - rc)
        w_hist[k] = np.append(w, wc)
        contrib[k] = np.concatenate([asset_c, [cash_c, -fee, cost_c]])

    levels = pd.DataFrame({"TR": tr, "ER": er}, index=dates)
    weights = pd.DataFrame(w_hist, index=dates, columns=assets + ["CASH"])
    contributions = pd.DataFrame(contrib, index=dates,
                                 columns=assets + ["CASH", "FEE", "COST"])
    rebalances = pd.DataFrame(reb_rows).set_index("exec_date")
    target_df = pd.DataFrame(executed).T.sort_index()
    return IndexResult(code, spec["name"], levels, weights, contributions,
                       rebalances, target_df, spec)
