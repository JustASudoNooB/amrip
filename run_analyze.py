"""
AMRIP Phase 2 entry point: build a portfolio, backtest it net of costs, and
emit a tearsheet against benchmarks.

Usage:
    python run_analyze.py

Edit PORTFOLIO / BASE / REBALANCE / COST_BPS below, or import these functions.
Requires run_ingest.py to have populated data_store/ first.
"""
from __future__ import annotations
import pandas as pd

from portfolio import returns as ret
from portfolio import construct as con
from analytics import tearsheet as ts

# ---------------- user-editable portfolio spec ----------------
BASE = "INR"            # base currency: 'INR' or 'USD'
REBALANCE = "Q"         # 'M' | 'Q' | 'A' | 'NONE'
COST_BPS = 10.0         # round-trip transaction cost per unit turnover
RF_ANNUAL = 0.06        # risk-free for Sharpe/Sortino (INR ~6%; use ~0.04 for USD)

# weights need not sum to 1; they are normalized and the adjustment reported
PORTFOLIO = {
    "NIFTY50_TR": 0.35,
    "SP500_TR":   0.25,
    "UST_7_10Y":  0.15,
    "GOLD":       0.15,
    "BITCOIN":    0.10,
}
# --------------------------------------------------------------


def build_benchmarks(rets: pd.DataFrame) -> dict[str, pd.Series]:
    """Standard reference strategies, each backtested with the same cost model."""
    benches = {}
    # 60/40: equity = SP500_TR, bond = UST_7_10Y (fall back gracefully)
    eq = "SP500_TR" if "SP500_TR" in rets.columns else "NIFTY50_TR"
    bd = "UST_7_10Y" if "UST_7_10Y" in rets.columns else None
    if bd:
        b = con.backtest(rets, {eq: 0.6, bd: 0.4}, rebalance="Q", cost_bps=COST_BPS)
        benches["60/40"] = b["net"]
    if "NIFTY50_TR" in rets.columns:
        benches["NIFTY50 TR"] = rets["NIFTY50_TR"]
    if "SP500_TR" in rets.columns:
        benches["S&P500 TR"] = rets["SP500_TR"]
    if "GOLD" in rets.columns:
        benches["Gold"] = rets["GOLD"]
    return benches


def main():
    print(f"Building return matrix (base={BASE}) ...")
    rets = ret.build_return_matrix(base=BASE, include_cmt_bond=False, prefer_tr=True)
    print(f"  assets available: {list(rets.columns)}")
    print(f"  window: {rets.index.min().date()} -> {rets.index.max().date()} "
          f"({len(rets)} months)")

    bt = con.backtest(rets, PORTFOLIO, rebalance=REBALANCE, cost_bps=COST_BPS)
    rep = bt["norm_report"]
    if rep["adjusted"]:
        print(f"  weights normalized from sum={rep['raw_sum']:.3f} -> 1.000")

    series_map = {"Portfolio (net)": bt["net"], "Portfolio (gross)": bt["gross"]}
    series_map.update(build_benchmarks(rets))

    notes = [
        f"Base currency {BASE}; cross-currency assets translated via USD/INR (FX is an exposure).",
        f"Rebalance {REBALANCE}, transaction cost {COST_BPS:.0f} bps on turnover, charged from day one.",
        "Equity uses total-return proxies (NIFTYBEES, ^SP500TR), not price indices.",
        "yfinance-only sourcing: all data point-in-time (no revisions, no vintage problem).",
        "Regime engine will be MARKET-BASED; CPI/GDP/PMI unavailable on yfinance (documented gaps).",
        "Monthly frequency; tail/VaR analysis will use daily data in the risk engine.",
        "Bitcoin shortens the common window; see N (periods).",
    ]
    ts.save_report(series_map, title=f"AMRIP Tearsheet ({BASE})",
                   rf_annual=RF_ANNUAL, freq="M",
                   bench_for_ir="60/40", notes=notes, make_charts=True)

    # gross-vs-net cost drag, an honesty check
    drag = (1 + bt["gross"]).prod() - (1 + bt["net"]).prod()
    print(f"  cumulative cost drag (gross-net): {drag*100:.2f} pct of terminal wealth")
    print("\nDone. See outputs/tearsheet.md and outputs/*.png")


if __name__ == "__main__":
    main()
