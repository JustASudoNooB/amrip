"""
Module 2 output: the tearsheet.

Assembles the metric table for the portfolio against benchmarks, writes a
markdown report and a CSV, and (optionally) saves charts as PNG. Pure files,
no web UI.
"""
from __future__ import annotations
from pathlib import Path
import pandas as pd

from config import ROOT
from analytics import metrics as mx

OUT = ROOT / "outputs"
OUT.mkdir(exist_ok=True)


def metric_table(series_map: dict[str, pd.Series], rf_annual: float = 0.0,
                 freq: str = "M", bench_for_ir: str | None = None) -> pd.DataFrame:
    """series_map: {name: monthly return series}. One column per strategy/benchmark."""
    bench = series_map.get(bench_for_ir) if bench_for_ir else None
    cols = {}
    for name, r in series_map.items():
        b = bench if (bench is not None and name != bench_for_ir) else None
        cols[name] = mx.summary(r.dropna(), rf_annual=rf_annual, freq=freq, bench=b)
    df = pd.DataFrame(cols)
    return df


def _fmt(df: pd.DataFrame) -> pd.DataFrame:
    pct_rows = {"Total Return", "CAGR", "Ann. Return", "Ann. Vol", "Max Drawdown"}
    int_rows = {"N (periods)"}

    def fmt_cell(row, v):
        if pd.isna(v):
            return "—"
        if row in pct_rows:
            return f"{v*100:,.2f}%"
        if row in int_rows:
            return f"{int(v)}"
        return f"{v:,.2f}"

    # build a fresh object-dtype frame to avoid in-place dtype conflicts
    out = pd.DataFrame(index=df.index, columns=df.columns, dtype=object)
    for row in df.index:
        for col in df.columns:
            out.at[row, col] = fmt_cell(row, df.at[row, col])
    return out


def save_report(series_map: dict[str, pd.Series], title: str = "AMRIP Tearsheet",
                rf_annual: float = 0.0, freq: str = "M",
                bench_for_ir: str | None = None, notes: list[str] | None = None,
                make_charts: bool = True) -> dict:
    table = metric_table(series_map, rf_annual, freq, bench_for_ir)
    fmt = _fmt(table)

    csv_path = OUT / "tearsheet.csv"
    table.to_csv(csv_path)

    md = [f"# {title}", "",
          f"Frequency: {freq} | Risk-free (annual): {rf_annual*100:.2f}% | "
          f"IR benchmark: {bench_for_ir or '—'}", ""]
    if notes:
        md += ["## Notes", ""] + [f"- {n}" for n in notes] + [""]
    md += ["## Metrics", "", fmt.to_markdown(), ""]
    md_path = OUT / "tearsheet.md"
    Path(md_path).write_text("\n".join(md))

    chart_paths = []
    if make_charts:
        chart_paths = _charts(series_map, freq)

    print(f"[INFO] tearsheet -> {md_path}")
    print(f"[INFO] tearsheet -> {csv_path}")
    for c in chart_paths:
        print(f"[INFO] chart -> {c}")
    return dict(table=table, formatted=fmt, md=md_path, csv=csv_path, charts=chart_paths)


def _charts(series_map: dict[str, pd.Series], freq: str) -> list[Path]:
    try:
        import matplotlib
        matplotlib.use("Agg")
        import matplotlib.pyplot as plt
    except ImportError:
        print("[WARN] matplotlib not installed; skipping charts.")
        return []

    paths = []
    # 1) growth of 1
    fig, ax = plt.subplots(figsize=(9, 5))
    for name, r in series_map.items():
        wealth = (1 + r.dropna()).cumprod()
        ax.plot(wealth.index, wealth.values, label=name)
    ax.set_title("Growth of 1"); ax.set_yscale("log"); ax.legend(); ax.grid(alpha=0.3)
    p = OUT / "growth_of_1.png"; fig.savefig(p, dpi=130, bbox_inches="tight"); plt.close(fig)
    paths.append(p)

    # 2) drawdowns
    fig, ax = plt.subplots(figsize=(9, 5))
    for name, r in series_map.items():
        dd = mx.drawdown_series(r.dropna())
        ax.plot(dd.index, dd.values * 100, label=name)
    ax.set_title("Drawdown (%)"); ax.legend(); ax.grid(alpha=0.3)
    p = OUT / "drawdowns.png"; fig.savefig(p, dpi=130, bbox_inches="tight"); plt.close(fig)
    paths.append(p)

    # 3) rolling 12m Sharpe of the first (portfolio) series
    first = next(iter(series_map))
    rs = mx.rolling_sharpe(series_map[first].dropna(), window=12, freq=freq)
    fig, ax = plt.subplots(figsize=(9, 5))
    ax.plot(rs.index, rs.values); ax.axhline(0, color="k", lw=0.7)
    ax.set_title(f"Rolling 12m Sharpe — {first}"); ax.grid(alpha=0.3)
    p = OUT / "rolling_sharpe.png"; fig.savefig(p, dpi=130, bbox_inches="tight"); plt.close(fig)
    paths.append(p)
    return paths
