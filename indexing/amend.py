"""Methodology change impact: rerun an index with amended parameters and draft
the amendment note for INDEX_RULEBOOK.md section 9.

    python run_index.py amend MAVT --set cost_bps=8 --reason "wider G-Sec ETF spreads"
    python run_index.py amend XMOM --drop-asset NDX --reason "constituent delisted"
"""
from __future__ import annotations

import copy
from datetime import date
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd

from . import analytics as an
from .engine import calculate_index

SECTION = {
    "cost_bps": "8 (Costs and fees)",
    "fee_bps_pa": "8 (Costs and fees)",
    "rebalance": "6 (Rebalancing and calendar)",
    "execution_lag": "2 (Definitions: Execution Date)",
    "assets": "3 (Constituents and data)",
    "params": {"MAVT": "4.1 (MAVT weighting)", "XMOM": "4.2 (XMOM weighting)"},
}


def _parse_value(v: str):
    for cast in (int, float):
        try:
            return cast(v)
        except ValueError:
            pass
    return {"true": True, "false": False}.get(v.lower(), v)


def apply_changes(spec: dict, sets: list[str], drop: list[str], add: list[str]) -> tuple[dict, list[dict]]:
    new = copy.deepcopy(spec)
    changes = []
    for item in sets or []:
        key, val = item.split("=", 1)
        val = _parse_value(val)
        node, parts = new, key.split(".")
        for p in parts[:-1]:
            node = node[p]
        if parts[-1] not in node:
            raise KeyError(f"unknown parameter: {key}")
        changes.append({"parameter": key, "old": node[parts[-1]], "new": val})
        node[parts[-1]] = val
    if drop or add:
        old_assets = list(new["assets"])
        new["assets"] = [a for a in old_assets if a not in (drop or [])] + list(add or [])
        changes.append({"parameter": "assets", "old": old_assets, "new": new["assets"]})
    if not changes:
        raise ValueError("no change requested")
    return new, changes


def _section(code: str, parameter: str) -> str:
    root = parameter.split(".")[0]
    sec = SECTION.get(root, "n/a")
    return sec.get(code, "4") if isinstance(sec, dict) else sec


def impact(code: str, spec: dict, new_spec: dict, prices: pd.DataFrame,
           cash: pd.Series, borrow_spread: float = 0.0) -> dict:
    before = calculate_index(code, spec, prices, cash, borrow_spread)
    after = calculate_index(code, new_spec, prices, cash, borrow_spread)
    common = before.levels.index.intersection(after.levels.index)
    b = before.levels.loc[common, "TR"]
    a = after.levels.loc[common, "TR"]
    b, a = b / b.iloc[0] * 100, a / a.iloc[0] * 100

    rows = {}
    for label, lv, res in (("Current", b, before), ("Amended", a, after)):
        s = an.performance_stats(lv, cash)
        t = an.turnover_stats(res.rebalances, res.levels)
        rows[label] = {"CAGR": s["cagr"], "Volatility": s["vol"], "Sharpe": s["sharpe"],
                       "Max drawdown": s["max_drawdown"], "Turnover p.a.": t["turnover_pa"],
                       "Cost drag p.a.": t["cost_drag_pa"]}
    table = pd.DataFrame(rows)
    table["Change"] = table["Amended"] - table["Current"]

    rb, ra = b.pct_change().dropna(), a.pct_change().dropna()
    diff = ra - rb
    return {
        "before": before, "after": after, "levels": pd.DataFrame({"Current": b, "Amended": a}),
        "table": table,
        "tracking_error": float(diff.std() * np.sqrt(252)),
        "correlation": float(rb.corr(ra)),
        "end_level_diff": float(a.iloc[-1] / b.iloc[-1] - 1),
        "max_daily_diff": float(diff.abs().max()),
    }


def _fmt(metric: str, v: float) -> str:
    if metric in ("Sharpe",):
        return f"{v:.2f}"
    if metric == "Turnover p.a.":
        return f"{v:.2f}x"
    return f"{v * 100:.2f}%"


def draft_note(code: str, name: str, changes: list[dict], res: dict, reason: str,
               version: str) -> str:
    next_exec = "the next Execution Date after approval"
    lines = [f"### {code} v{version} amendment (draft, {date.today():%d %b %Y})", "",
             f"**Index:** {name}  ", f"**Reason:** {reason}  ",
             f"**Effective:** {next_exec}. Published history is not restated.", "",
             "| Rulebook section | Parameter | Current | Amended |", "|---|---|---|---|"]
    for c in changes:
        lines.append(f"| {_section(code, c['parameter'])} | `{c['parameter']}` | {c['old']} | {c['new']} |")
    lines += ["", f"**Impact on simulated history** ({res['levels'].index[0]:%b %Y} to "
              f"{res['levels'].index[-1]:%b %Y}):", "",
              "| Metric | Current | Amended | Change |", "|---|---|---|---|"]
    for metric, row in res["table"].iterrows():
        chg = row["Change"]
        chg_s = f"{chg:+.2f}" if metric == "Sharpe" else (
            f"{chg:+.2f}x" if metric == "Turnover p.a." else f"{chg * 1e4:+.0f} bps")
        lines.append(f"| {metric} | {_fmt(metric, row['Current'])} | {_fmt(metric, row['Amended'])} | {chg_s} |")
    lines += ["",
              f"Tracking error of amended vs current index: {res['tracking_error'] * 100:.2f}% p.a.; "
              f"daily return correlation {res['correlation']:.4f}; cumulative level difference "
              f"{res['end_level_diff'] * 100:+.2f}%.", "",
              "Classification: " + ("minor amendment (parameter change, objective unchanged)."
                                    if all(c["parameter"] != "assets" for c in changes) else
                                    "universe change: confirm with structuring whether a new index is required."),
              ""]
    return "\n".join(lines)


def run_amend(code: str, spec: dict, prices: pd.DataFrame, cash: pd.Series, sets, drop, add,
              reason: str, out_dir: Path, borrow_spread: float = 0.0) -> Path:
    new_spec, changes = apply_changes(spec, sets, drop, add)
    res = impact(code, spec, new_spec, prices, cash, borrow_spread)
    out = out_dir / "amendments"
    out.mkdir(parents=True, exist_ok=True)
    existing = len(list(out.glob(f"{code}_v1.*.md")))
    version = f"1.{existing + 1}"
    note = draft_note(code, spec["name"], changes, res, reason, version)
    path = out / f"{code}_v{version}.md"
    path.write_text(note)

    fig, (ax1, ax2) = plt.subplots(2, 1, figsize=(8, 5.5), sharex=True,
                                   gridspec_kw={"height_ratios": [2, 1]})
    res["levels"].plot(ax=ax1, color=["#1f3a5f", "#d9822b"], lw=1)
    ax1.set_title(f"{code}: current vs amended methodology", loc="left", fontweight="bold")
    ax1.set_yscale("log")
    ax1.legend(frameon=False)
    (res["levels"]["Amended"] / res["levels"]["Current"] - 1).plot(ax=ax2, color="#1f3a5f", lw=1)
    ax2.axhline(0, color="grey", lw=0.5)
    ax2.set_title("Cumulative difference (amended / current - 1)", loc="left", fontsize=9)
    for ax in (ax1, ax2):
        ax.spines[["top", "right"]].set_visible(False)
    fig.tight_layout()
    fig.savefig(out / f"{code}_v{version}.png", dpi=130)
    plt.close(fig)
    print(note)
    return path
