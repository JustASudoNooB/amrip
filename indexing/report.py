"""Client factsheet (PDF) and CSV report pack."""
from __future__ import annotations

import textwrap
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
from matplotlib.backends.backend_pdf import PdfPages

from . import analytics as an

NAVY, GREY, ORANGE = "#1f3a5f", "#8a8f98", "#d9822b"
PALETTE = ["#1f3a5f", "#d9822b", "#4f9d69", "#8e5ea2", "#c4c4c4"]
plt.rcParams.update({"font.size": 8, "axes.spines.top": False, "axes.spines.right": False,
                     "axes.titlesize": 9, "axes.titleweight": "bold"})


def _pct(x, d=1):
    return "n/a" if x is None or pd.isna(x) else f"{x * 100:.{d}f}%"


def _table(ax, df: pd.DataFrame, title: str, col_width=None, fontsize=7):
    ax.axis("off")
    ax.set_title(title, loc="left")
    tbl = ax.table(cellText=df.values, colLabels=list(df.columns), rowLabels=list(df.index),
                   loc="upper left", cellLoc="right", colWidths=col_width)
    tbl.auto_set_font_size(False)
    tbl.set_fontsize(fontsize)
    tbl.scale(1, 1.25)
    for (r, c), cell in tbl.get_celld().items():
        cell.set_edgecolor("#dddddd")
        if r == 0 or c == -1:
            cell.set_text_props(weight="bold", color=NAVY)


def _costs(c) -> str:
    if isinstance(c, dict):
        return ", ".join(f"{k} {v} bps" for k, v in c.items())
    return f"{c} bps"


def _watermark(fig, synthetic: bool):
    if synthetic:
        fig.text(0.5, 0.5, "SYNTHETIC TEST DATA - NOT REAL PERFORMANCE", rotation=35,
                 ha="center", va="center", fontsize=26, color="red", alpha=0.18)


def _header(fig, res, subtitle):
    fig.text(0.06, 0.965, res.name, fontsize=15, weight="bold", color=NAVY)
    fig.text(0.06, 0.945, f"{res.code} | {subtitle}", fontsize=8, color=GREY)


def factsheet(res, prices: pd.DataFrame, cash_rate: pd.Series, stress_hist: pd.DataFrame,
              stress_hypo: pd.DataFrame, oversight_summary: pd.DataFrame, path: Path,
              synthetic: bool = False):
    lv = res.levels
    bench_key = res.spec.get("benchmark")
    bench = prices[bench_key].reindex(lv.index).ffill() if bench_key else None
    if bench is not None:
        bench = bench / bench.iloc[0] * res.spec["base_level"]

    stats_idx = an.performance_stats(lv["TR"], cash_rate)
    stats_er = an.performance_stats(lv["ER"])
    stats_b = an.performance_stats(bench, cash_rate) if bench is not None else None
    turn = an.turnover_stats(res.rebalances, lv)
    asof = lv.index[-1].date()

    with PdfPages(path) as pdf:
        # ------------------------------------------------------------ page 1
        fig = plt.figure(figsize=(8.27, 11.69))
        _header(fig, res, f"Factsheet as of {asof} | Base {stats_idx['start']} = {res.spec['base_level']:.0f}")
        rule = res.spec
        desc = (f"Strategy: {rule['strategy'].replace('_', ' ')}. Universe: {', '.join(rule['assets'])}. "
                f"Rebalanced {rule['rebalance']} (signal on first index business day, executed T+{rule['execution_lag']})"
                + (f", plus daily volatility control (band {rule['vol_control']['band']:.0%})" if rule.get('vol_control') else "")
                + f". Rebalance cost {_costs(rule['cost_bps'])} of turnover; index fee {rule['fee_bps_pa']} bps p.a.")
        fig.text(0.06, 0.935, textwrap.fill(desc, 120), fontsize=7.5, va="top")

        ax = fig.add_axes([0.06, 0.62, 0.88, 0.26])
        ax.plot(lv.index, lv["TR"], color=NAVY, lw=1.2, label=f"{res.code} TR")
        ax.plot(lv.index, lv["ER"], color=NAVY, lw=0.9, ls="--", label=f"{res.code} ER")
        if bench is not None:
            ax.plot(bench.index, bench, color=ORANGE, lw=1.0, label=f"{bench_key} (rebased)")
        ax.set_title("Cumulative performance", loc="left")
        ax.legend(frameon=False, loc="upper left")
        ax.set_yscale("log")

        cols = ["Index TR", "Index ER"] + ([bench_key] if bench is not None else [])
        keys = [("cagr", "CAGR"), ("vol", "Volatility"), ("sharpe", "Sharpe (vs cash)"),
                ("max_drawdown", "Max drawdown"), ("calmar", "Calmar"),
                ("pct_positive_months", "% positive months")]
        data = []
        for k, label in keys:
            vals = [stats_idx[k], stats_er[k]] + ([stats_b[k]] if stats_b else [])
            fmt = (lambda v: f"{v:.2f}") if k in ("sharpe", "calmar") else _pct
            if k == "sharpe":
                vals[1] = None   # ER Sharpe is already excess; avoid double counting
            data.append([fmt(v) if v is not None else "-" for v in vals])
        ax_t = fig.add_axes([0.2, 0.40, 0.32, 0.18])
        _table(ax_t, pd.DataFrame(data, index=[l for _, l in keys], columns=cols), "Key statistics")

        comp = res.weights.iloc[-1]
        ax_c = fig.add_axes([0.64, 0.42, 0.30, 0.15])
        ax_c.barh(comp.index[::-1], comp.values[::-1], color=[GREY] + [NAVY] * (len(comp) - 1))
        for i, v in enumerate(comp.values[::-1]):
            ax_c.text(v, i, f" {v:.1%}", va="center", fontsize=7)
        ax_c.axvline(0, color="black", lw=0.5)
        ax_c.set_title(f"Current composition ({asof})", loc="left")

        yr_idx = lv["TR"].groupby(lv.index.year).last()
        yr_ret = yr_idx.pct_change()
        yr_ret.iloc[0] = yr_idx.iloc[0] / lv["TR"].iloc[0] - 1
        yr = pd.DataFrame({"Index TR": yr_ret})
        if bench is not None:
            b = bench.groupby(bench.index.year).last()
            br = b.pct_change()
            br.iloc[0] = b.iloc[0] / bench.iloc[0] - 1
            yr[bench_key] = br
        yr = yr.map(_pct).T
        ax_y = fig.add_axes([0.14, 0.08, 0.80, 0.26])
        _table(ax_y, yr.iloc[:, -10:], "Calendar-year returns (last 10; first year partial)", fontsize=7)
        fig.text(0.06, 0.03, "Total return proxies: adjusted ETF closes. Past performance, simulated "
                 "before any live date, is not indicative of future results.", fontsize=6, color=GREY)
        _watermark(fig, synthetic)
        pdf.savefig(fig)
        plt.close(fig)

        # ------------------------------------------------------------ page 2
        fig = plt.figure(figsize=(8.27, 11.69))
        _header(fig, res, "Risk profile")
        ax = fig.add_axes([0.08, 0.70, 0.86, 0.2])
        ax.fill_between(lv.index, an.drawdown(lv["TR"]), 0, color=NAVY, alpha=0.6, label=res.code)
        if bench is not None:
            ax.plot(bench.index, an.drawdown(bench), color=ORANGE, lw=0.8, label=bench_key)
        ax.set_title("Drawdown", loc="left")
        ax.legend(frameon=False)

        ax = fig.add_axes([0.08, 0.42, 0.86, 0.2])
        ax.plot(lv.index, an.rolling_vol(lv["TR"]), color=NAVY, lw=1, label="Realised vol (63d)")
        tgt = res.spec["params"].get("target_vol")
        if tgt:
            ax.axhline(tgt, color=ORANGE, ls="--", lw=1, label=f"Target {tgt:.0%}")
        ax.set_title("Rolling volatility", loc="left")
        ax.legend(frameon=False)

        ax = fig.add_axes([0.08, 0.12, 0.86, 0.22])
        w = res.weights.drop(columns="CASH").resample("ME").last()
        ax.stackplot(w.index, w.T.values, labels=w.columns, colors=PALETTE[:len(w.columns)], alpha=0.85)
        ax.set_title("Asset exposure over time (month-end; above 100% = borrowed cash)", loc="left")
        ax.legend(frameon=False, ncol=len(w.columns), loc="upper left")
        _watermark(fig, synthetic)
        pdf.savefig(fig)
        plt.close(fig)

        # ------------------------------------------------------------ page 3
        fig = plt.figure(figsize=(8.27, 11.69))
        _header(fig, res, "Attribution, stress and operations")
        attr = an.attribution_by_year(res.contributions, lv["TR"]).iloc[-8:]
        _table(fig.add_axes([0.1, 0.68, 0.86, 0.24]), attr.map(lambda v: _pct(v, 2)),
               "Return attribution by calendar year (contribution, last 8 years)", fontsize=6.5)

        hist = stress_hist[[c for c in stress_hist.columns if c in (res.code, *res.spec["assets"])]]
        _table(fig.add_axes([0.2, 0.50, 0.76, 0.12]), hist.map(_pct),
               "Historical stress windows (total return over window)", fontsize=7)

        _table(fig.add_axes([0.2, 0.33, 0.76, 0.12]), stress_hypo.map(lambda v: _pct(v, 2)),
               "Hypothetical instantaneous shocks on current composition", fontsize=7)

        ops = pd.DataFrame({"Value": [
            turn["rebalances"], f"{turn['turnover_pa']:.2f}x", _pct(turn["cost_drag_pa"], 2),
            _pct(turn["avg_turnover"], 1)]},
            index=["Rebalances", "Turnover per year", "Cost drag per year", "Average turnover per rebalance"])
        _table(fig.add_axes([0.32, 0.17, 0.2, 0.1]), ops, "Turnover and costs", fontsize=7)

        if not oversight_summary.empty:
            ov = oversight_summary.set_index("check")
            _table(fig.add_axes([0.72, 0.17, 0.24, 0.1]), ov, "Data oversight exceptions", fontsize=6.5)
        _watermark(fig, synthetic)
        pdf.savefig(fig)
        plt.close(fig)


def write_csv_pack(res, out_dir: Path):
    out_dir.mkdir(parents=True, exist_ok=True)
    res.levels.to_csv(out_dir / f"{res.code}_levels.csv")
    res.weights.to_csv(out_dir / f"{res.code}_weights.csv")
    res.targets.to_csv(out_dir / f"{res.code}_target_weights.csv")
    res.rebalances.to_csv(out_dir / f"{res.code}_rebalances.csv")
    an.attribution_by_year(res.contributions, res.levels["TR"]).to_csv(
        out_dir / f"{res.code}_attribution.csv")


def options_report(cost: pd.DataFrame, snapshot: pd.DataFrame, greeks_df: pd.DataFrame,
                   hedge: dict[str, pd.DataFrame], hedge_stats: pd.DataFrame, cfg: dict,
                   path: Path, synthetic: bool = False):
    names = list(snapshot.index)
    colors = {n: c for n, c in zip(names, [NAVY, ORANGE, "#4f9d69"])}
    with PdfPages(path) as pdf:
        # ------------------------------------------------------------ page 1
        fig = plt.figure(figsize=(8.27, 11.69))
        fig.text(0.06, 0.965, "Options on the indices", fontsize=15, weight="bold", color=NAVY)
        fig.text(0.06, 0.945, f"{' vs '.join(names)} | pricing vol = trailing "
                 f"{cfg['vol_window']}-day realised vol | as of {cost.index[-1]:%d %b %Y}",
                 fontsize=8, color=GREY)

        ax = fig.add_axes([0.08, 0.66, 0.86, 0.24])
        for n in cost.columns:
            ax.plot(cost.index, cost[n] * 100, color=colors.get(n, GREY), lw=1.1, label=n)
        ax.set_title(f"Cost of a {cfg['tenor_years']:g}Y at-the-money-forward call (% of notional, month-end)",
                     loc="left")
        ax.legend(frameon=False)

        desc = cost.describe().loc[["mean", "std", "min", "max"]].T * 100
        desc.columns = ["Mean", "Std dev", "Min", "Max"]
        _table(fig.add_axes([0.22, 0.52, 0.5, 0.08]), desc.map(lambda v: f"{v:.2f}%"),
               "Call cost through time (% of notional)", fontsize=7)

        ra = cfg["range_accrual"]
        snap = pd.DataFrame({
            "Pricing vol": snapshot["pricing_vol"].map(_pct),
            "ATMF call": snapshot["atmf_call"].map(lambda v: f"{v:.2f}"),
            "ATMF put": snapshot["atmf_put"].map(lambda v: f"{v:.2f}"),
            "90% put": snapshot["put_90"].map(lambda v: f"{v:.2f}"),
            f"Digital {cfg['digital_strike']:.0%} flat": snapshot["digital_flat"].map(lambda v: f"{v:.2f}"),
            "Digital w/ skew": snapshot["digital_skew"].map(lambda v: f"{v:.2f}"),
            "Range accrual": snapshot["range_accrual"].map(lambda v: f"{v:.2f}"),
        })
        _table(fig.add_axes([0.16, 0.36, 0.8, 0.1]), snap,
               f"Today's prices per 100 notional ({cfg['tenor_years']:g}Y; digital pays 100)", fontsize=6.5)
        notes = (f"Range accrual: pays {ra['coupon']:.0%} p.a. x fraction of daily fixings within "
                 f"[{ra['lower']:.0%}, {ra['upper']:.0%}] of initial spot over {ra['tenor_years']:g}Y; "
                 f"maximum value {snapshot['range_accrual_max'].iloc[0]:.2f}. Digital with skew uses "
                 f"d(vol)/d(lnK) = {cfg['skew']}; the skew term (minus vega x dVol/dK) is why equity "
                 "upside digitals cost more than their flat-vol price.")
        fig.text(0.08, 0.31, textwrap.fill(notes, 125), fontsize=7, va="top")

        hs = hedge_stats.T
        hs_fmt = pd.DataFrame({c: [
            f"{int(hs.loc['months', c])}", _pct(hs.loc["avg_premium_pct", c], 2),
            _pct(hs.loc["avg_pnl_pct", c], 2), _pct(hs.loc["pnl_std_pct", c], 2),
            _pct(hs.loc["pnl_5th_pct", c], 2), _pct(hs.loc["pct_months_losing", c], 0),
            f"{hs.loc['worst_pnl_vs_premium', c]:.1f}x", _pct(hs.loc["vol_forecast_error", c], 1)]
            for c in hs.columns},
            index=["Months", "Avg premium", "Avg seller P&L", "P&L std dev", "P&L 5th pct",
                   "% months losing", "Worst P&L / premium", "Avg |realised - priced vol|"])
        _table(fig.add_axes([0.3, 0.06, 0.45, 0.18]), hs_fmt,
               f"Dealer hedging study: sell {cfg['hedge_study']['tenor_days']}-day ATM call monthly, "
               "delta-hedge daily (% of spot)", fontsize=7)
        _watermark(fig, synthetic)
        pdf.savefig(fig)
        plt.close(fig)

        # ------------------------------------------------------------ page 2
        fig = plt.figure(figsize=(8.27, 11.69))
        fig.text(0.06, 0.965, "Greeks through expiry and hedging outcomes", fontsize=15, weight="bold",
                 color=NAVY)
        fig.text(0.06, 0.945, f"Call struck at 100 on {names[-1]}-level vol "
                 f"({snapshot['pricing_vol'].iloc[-1]:.1%}); spot/strike held fixed as time passes",
                 fontsize=8, color=GREY)
        panels = [("gamma", "Gamma"), ("theta", "Theta (per calendar day)"),
                  ("vega", "Vega (per vol point)"), ("digital_delta", "Digital delta (payout 100)")]
        mcol = {m: c for m, c in zip(sorted(greeks_df["moneyness"].unique()), [ORANGE, NAVY, "#4f9d69"])}
        for k, (col, title) in enumerate(panels):
            ax = fig.add_axes([0.08 + (k % 2) * 0.46, 0.68 - (k // 2) * 0.27, 0.38, 0.18])
            for m, g in greeks_df.groupby("moneyness"):
                ax.plot(g["days_to_expiry"], g[col], color=mcol[m], lw=1.1, label=f"S/K = {m:.2f}")
            ax.invert_xaxis()
            ax.set_xlabel("days to expiry")
            ax.set_title(title, loc="left")
            if k == 0:
                ax.legend(frameon=False, fontsize=6.5)

        ax = fig.add_axes([0.08, 0.07, 0.86, 0.24])
        bins = np.linspace(min(h["pnl_pct"].min() for h in hedge.values()) * 100,
                           max(h["pnl_pct"].max() for h in hedge.values()) * 100, 40)
        for n, h in hedge.items():
            ax.hist(h["pnl_pct"] * 100, bins=bins, alpha=0.6, color=colors.get(n, GREY), label=n)
        ax.axvline(0, color="black", lw=0.6)
        ax.set_title("Distribution of monthly delta-hedged seller P&L (% of spot)", loc="left")
        ax.legend(frameon=False)
        _watermark(fig, synthetic)
        pdf.savefig(fig)
        plt.close(fig)


def robustness_report(tables: dict[str, pd.DataFrame], subperiods: pd.DataFrame,
                      etf_rel: pd.Series | None, etf_stats: dict | None, path: Path,
                      synthetic: bool = False):
    def fmt(df):
        out = df.copy().astype(object)
        for c in df.columns:
            out[c] = df[c].map(lambda v: f"{v:.2f}" if "Sharpe" in c else _pct(v))
        return out

    with PdfPages(path) as pdf:
        fig = plt.figure(figsize=(8.27, 11.69))
        fig.text(0.06, 0.965, "Robustness of the simulated history", fontsize=15, weight="bold", color=NAVY)
        fig.text(0.06, 0.945, "Each row recalculates the index from scratch with one change. "
                 "Sharpe interval: Lo (2002) i.i.d. approximation.", fontsize=8, color=GREY)
        y = 0.90
        for code, df in tables.items():
            h = 0.022 * (len(df) + 1)
            _table(fig.add_axes([0.32, y - h, 0.64, h]), fmt(df), f"{code}", fontsize=7)
            y -= h + 0.06
        h = 0.022 * (len(subperiods) + 1)
        _table(fig.add_axes([0.32, y - h, 0.64, h]), fmt(subperiods), "Sub-periods", fontsize=7)
        _watermark(fig, synthetic)
        pdf.savefig(fig)
        plt.close(fig)

        if etf_rel is not None and etf_stats:
            fig = plt.figure(figsize=(8.27, 11.69))
            fig.text(0.06, 0.965, "Listed ETF vs its underlying", fontsize=15, weight="bold", color=NAVY)
            fig.text(0.06, 0.945, "MON100 (NSE) vs Nasdaq-100 Total Return converted to INR "
                     "(prior US close x USD/INR)", fontsize=8, color=GREY)
            ax = fig.add_axes([0.08, 0.62, 0.86, 0.28])
            ax.plot(etf_rel.index, (etf_rel - 1) * 100, color=NAVY, lw=1)
            ax.axhline(0, color="grey", lw=0.5)
            ax.set_title("ETF cumulative performance relative to the underlying (%)", loc="left")
            s = etf_stats
            txt = (f"{s['start']} to {s['end']}: ETF {s['etf_cagr']:.1%} p.a. vs underlying "
                   f"{s['underlying_cagr']:.1%} p.a. (difference {s['difference_pa'] * 1e4:+.0f} bps p.a.). "
                   f"Largest gap {s['peak_relative']:+.1%} on {s['peak_date']}; "
                   f"{s['relative_at_end']:+.1%} at the end. The index uses the underlying, so "
                   "ETF premiums and expense drag do not enter index returns.")
            fig.text(0.08, 0.57, textwrap.fill(txt, 120), fontsize=8, va="top")
            _watermark(fig, synthetic)
            pdf.savefig(fig)
            plt.close(fig)
