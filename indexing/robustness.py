"""Robustness checks on the simulated history.

Answers the first questions a reviewer asks of any backtest:
  - Does the result depend on one constituent?    (leave-one-out)
  - Is it stable across periods?                  (2012-19 vs 2020-latest)
  - How precise is the Sharpe ratio?              (95% interval, Lo 2002 i.i.d. approximation)
  - How sensitive is it to costs, leverage and the daily vol control?
  - Does the listed ETF track its underlying?     (MON100 vs Nasdaq-100 TR in INR)
"""
from __future__ import annotations

import copy

import numpy as np
import pandas as pd

from . import analytics as an
from .engine import calculate_index


def _stats(level: pd.Series, cash: pd.Series) -> dict:
    s = an.performance_stats(level, cash)
    years = (level.index[-1] - level.index[0]).days / 365.25
    se = np.sqrt((1 + 0.5 * s["sharpe"] ** 2) / years)
    return {"CAGR": s["cagr"], "Vol": s["vol"], "Sharpe": s["sharpe"],
            "Sharpe 95% low": s["sharpe"] - 1.96 * se, "Sharpe 95% high": s["sharpe"] + 1.96 * se,
            "Max DD": s["max_drawdown"]}


def variants(code: str, spec: dict) -> dict[str, dict]:
    out = {"As published": spec}
    for a in spec["assets"]:
        v = copy.deepcopy(spec)
        v["assets"] = [x for x in spec["assets"] if x != a]
        if "top_n" in v["params"]:
            v["params"]["top_n"] = min(v["params"]["top_n"], len(v["assets"]) - 1)
        out[f"Without {a}"] = v
    v = copy.deepcopy(spec)
    v["cost_bps"] = ({k: 2 * c for k, c in spec["cost_bps"].items()}
                     if isinstance(spec["cost_bps"], dict) else 2 * spec["cost_bps"])
    out["Costs doubled"] = v
    if "max_leverage" in spec["params"]:
        v = copy.deepcopy(spec)
        v["params"]["max_leverage"] = 1.0
        out["No leverage"] = v
    if spec.get("vol_control"):
        v = copy.deepcopy(spec)
        v.pop("vol_control")
        out["Monthly only (no daily vol control)"] = v
    return out


def robustness_table(code: str, spec: dict, prices: pd.DataFrame, cash: pd.Series,
                     borrow_spread: float) -> pd.DataFrame:
    rows = {}
    for name, v in variants(code, spec).items():
        lv = calculate_index(code, v, prices, cash, borrow_spread).levels["TR"]
        rows[name] = _stats(lv, cash)
    return pd.DataFrame(rows).T


def subperiod_table(levels: dict[str, pd.Series], cash: pd.Series,
                    periods=(("2012", "2019"), ("2020", None))) -> pd.DataFrame:
    rows = {}
    for name, lv in levels.items():
        for a, b in periods:
            seg = lv.loc[a:b].dropna()
            label = f"{name} {a}-{b or seg.index[-1].year}"
            rows[label] = _stats(seg, cash)
    return pd.DataFrame(rows).T


def etf_vs_underlying(etf: pd.Series, underlying: pd.Series) -> tuple[pd.Series, dict]:
    """Cumulative relative performance of the listed ETF over its underlying (both INR)."""
    both = pd.concat([etf, underlying], axis=1, keys=["etf", "und"]).dropna()
    rel = (both["etf"] / both["etf"].iloc[0]) / (both["und"] / both["und"].iloc[0])
    years = (both.index[-1] - both.index[0]).days / 365.25
    cagr = lambda s: (s.iloc[-1] / s.iloc[0]) ** (1 / years) - 1
    peak = rel.idxmax()
    return rel, {
        "start": both.index[0].date(), "end": both.index[-1].date(),
        "etf_cagr": cagr(both["etf"]), "underlying_cagr": cagr(both["und"]),
        "difference_pa": cagr(both["etf"]) - cagr(both["und"]),
        "peak_relative": float(rel.max() - 1), "peak_date": peak.date(),
        "relative_at_end": float(rel.iloc[-1] - 1),
    }
