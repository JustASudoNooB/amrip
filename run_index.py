"""Command line entry point.

    python run_index.py download                 # fetch prices into data_store/index/prices.csv
    python run_index.py build                    # calculate indices, oversight log, factsheets
    python run_index.py build --synthetic        # same pipeline on simulated data (testing only)
    python run_index.py oversight --date 2026-10-07   # exceptions for one day
    python run_index.py shadow                 # independent recalculation of published levels
    python run_index.py options                # option pricing, Greeks, hedging study
    python run_index.py amend MAVT --set cost_bps=8 --reason "..."   # methodology change impact
"""
from __future__ import annotations

import argparse
import json
from pathlib import Path

import pandas as pd
import yaml

from indexing import analytics as an
from indexing import amend, clean, data, oversight, report, robustness, shadow, stress
from indexing import options as opt
from indexing.engine import calculate_index

ROOT = Path(__file__).resolve().parent
CONFIG = ROOT / "indexing" / "indices.yaml"


def out_dir(synthetic: bool) -> Path:
    return ROOT / "outputs" / ("index_synthetic" if synthetic else "index")


def spread(cfg) -> float:
    return cfg["cash"].get("borrow_spread_bps", 0) / 1e4


def load_config():
    with open(CONFIG, encoding="utf-8") as f:
        return yaml.safe_load(f)


def prepare(cfg, synthetic: bool):
    universe = cfg["data"]["universe"]
    holidays = data.load_holidays()
    special = data.load_special_sessions()
    if synthetic:
        raw = data.synthetic_prices(list(universe))
        if holidays is not None:   # mimic a vendor: no bars on holidays except muhurat sessions
            raw = raw.drop(raw.index.intersection(holidays.difference(special)))
        vendor = None
    else:
        vendor = data.load_prices()
        raw = data.construct_inputs(vendor, universe, cfg["data"]["calendar_asset"])
    o = cfg["oversight"]
    # calendar comes from what the vendor delivered; repairs only touch prices
    calendar = data.build_calendar(raw, cfg["data"]["calendar_asset"], holidays)
    repaired, repair_log = clean.repair_spikes(raw.reindex(calendar), o["jump_abs"],
                                               o["repair_max_days"], o["repair_tol"])
    source, elig_log = clean.apply_eligibility(repaired, universe)
    aligned, filled = data.align_to_calendar(source, calendar, o["max_ffill_days"])
    rate_csv = cfg["cash"].get("rate_csv")
    cash = data.cash_rate_series(calendar, cfg["cash"]["rate_annual"],
                                 str(ROOT / rate_csv) if rate_csv and not synthetic else None)
    return {"synthetic": synthetic, "vendor": vendor, "raw": raw, "source": source, "calendar": calendar,
            "aligned": aligned, "filled": filled, "cash": cash, "holidays": holidays,
            "special": special, "data_log": repair_log + elig_log}


def run_checks(cfg, m, results):
    return oversight.run_oversight(m["raw"], m["aligned"], m["filled"], m["calendar"], results,
                                   cfg, m["holidays"], m["special"], source=m["source"],
                                   extra=m["data_log"])


def cmd_download(cfg, _):
    prices = data.download_prices(cfg["data"]["universe"], cfg["data"]["start"],
                                  reference=cfg["data"].get("reference"))
    print(prices.notna().sum().rename("observations").to_string())
    print(f"first valid date per series:\n{prices.apply(lambda s: s.first_valid_index()).to_string()}")


def cmd_build(cfg, args):
    m = prepare(cfg, args.synthetic)
    aligned, cash = m["aligned"], m["cash"]
    out = out_dir(args.synthetic)
    out.mkdir(parents=True, exist_ok=True)

    results = [calculate_index(code, spec, aligned, cash, spread(cfg)) for code, spec in cfg["indices"].items()]
    log = run_checks(cfg, m, results)
    log.to_csv(out / "oversight_log.csv", index=False)
    ov_summary = oversight.summarise(log)

    hist = stress.historical_stress({r.code: r.levels["TR"] for r in results}, aligned,
                                    cfg["stress"]["historical"])
    hist.to_csv(out / "stress_historical.csv")

    summary = {}
    for res in results:
        hypo = stress.hypothetical_stress(res.weights.iloc[-1], cfg["stress"]["hypothetical"])
        hypo.to_csv(out / f"{res.code}_stress_hypothetical.csv")
        report.write_csv_pack(res, out)
        report.factsheet(res, aligned, cash, hist, hypo, ov_summary,
                         out / f"{res.code}_factsheet.pdf", synthetic=args.synthetic)
        stats = an.performance_stats(res.levels["TR"], cash)
        stats.update(an.turnover_stats(res.rebalances, res.levels))
        tgt = res.spec["params"].get("target_vol")
        if tgt:
            stats.update({f"vol_{k}": v for k, v in an.realised_vs_target(res.levels["TR"], tgt).items()})
        summary[res.code] = stats

    run_options(cfg, m, results, out)
    run_robustness(cfg, m, results, out)
    shadow_rows = [shadow.run_shadow(r.code, r.spec, aligned, cash, out, borrow_spread=spread(cfg)) for r in results]
    pd.DataFrame(shadow_rows).to_csv(out / "shadow_check.csv", index=False)

    bench = cfg["indices"][results[0].code]["benchmark"]
    start = min(r.levels.index[0] for r in results)
    summary[f"{bench}_benchmark"] = an.performance_stats(aligned[bench].loc[start:].dropna(), cash)

    with open(out / "summary.json", "w") as f:
        json.dump(summary, f, indent=2, default=str)

    tbl = pd.DataFrame(summary).T[["start", "cagr", "vol", "sharpe", "max_drawdown", "calmar"]]
    print(tbl.to_string(float_format=lambda v: f"{v:.4f}"))
    print("\nOversight exceptions:")
    print(ov_summary.to_string(index=False) if not ov_summary.empty else "none")
    print("\nShadow recalculation:")
    print(pd.DataFrame(shadow_rows).to_string(index=False))
    print(f"\nOutputs written to {out}")


def cmd_oversight(cfg, args):
    m = prepare(cfg, args.synthetic)
    results = [calculate_index(code, spec, m["aligned"], m["cash"], spread(cfg)) for code, spec in cfg["indices"].items()]
    log = run_checks(cfg, m, results)
    day = pd.Timestamp(args.date).date() if args.date else m["calendar"][-1].date()
    today = log[(log["date"] == day) | log["date"].isna()]
    print(f"Oversight for {day}: {len(today)} exception(s)")
    print(today.to_string(index=False) if len(today) else "clean - index can be published")
    for res in results:
        if pd.Timestamp(day) in res.levels.index:
            print(f"{res.code}: TR {res.levels.loc[pd.Timestamp(day), 'TR']:.4f}")


def cmd_shadow(cfg, args):
    """Re-check already published files (e.g. after a manual fix to an output)."""
    m = prepare(cfg, args.synthetic)
    out = out_dir(args.synthetic)
    rows = [shadow.run_shadow(code, spec, m["aligned"], m["cash"], out, borrow_spread=spread(cfg))
            for code, spec in cfg["indices"].items()]
    print(pd.DataFrame(rows).to_string(index=False))


def cmd_amend(cfg, args):
    m = prepare(cfg, args.synthetic)
    out = out_dir(args.synthetic)
    path = amend.run_amend(args.index, cfg["indices"][args.index], m["aligned"], m["cash"],
                           args.set, args.drop_asset, args.add_asset, args.reason, out,
                           borrow_spread=spread(cfg))
    print(f"Draft written to {path}")


def run_options(cfg, m, results, out):
    oc = cfg["options"]
    r = float(m["cash"].mean())
    by_code = {res.code: res for res in results}
    levels, carries = {}, {}
    for name in oc["underlyings"]:
        if name in by_code:
            levels[name] = by_code[name].levels["TR"]
            carries[name] = r - by_code[name].spec["fee_bps_pa"] / 1e4
        else:
            levels[name] = m["aligned"][name].dropna()
            carries[name] = r
    start = max(lv.index[0] for lv in levels.values())
    levels = {k: v.loc[start:] for k, v in levels.items()}

    od = out / "options"
    od.mkdir(exist_ok=True)
    cost = opt.option_cost_history(levels, oc["vol_window"], oc["tenor_years"], r)
    snap = opt.pricing_snapshot(levels, carries, oc, r)
    ref = list(levels)[-1]
    g = opt.greeks_through_expiry(float(snap.loc[ref, "pricing_vol"]), r, carries[ref],
                                  oc["greeks"]["days"], oc["greeks"]["moneyness"])
    hedge = {k: opt.hedge_study(v, oc["vol_window"], oc["hedge_study"]["tenor_days"])
             for k, v in levels.items()}
    stats = pd.DataFrame({k: opt.hedge_summary(h) for k, h in hedge.items()}).T

    cost.to_csv(od / "atmf_call_cost_history.csv")
    snap.to_csv(od / "pricing_snapshot.csv")
    g.to_csv(od / "greeks_through_expiry.csv", index=False)
    stats.to_csv(od / "hedge_study_summary.csv")
    for k, h in hedge.items():
        h.to_csv(od / f"hedge_study_{k}.csv")
    report.options_report(cost, snap, g, hedge, stats, oc, od / "options_on_indices.pdf",
                          synthetic=m.get("synthetic", False))
    return cost, snap, stats


def run_robustness(cfg, m, results, out):
    aligned, cash = m["aligned"], m["cash"]
    tables = {r.code: robustness.robustness_table(r.code, r.spec, aligned, cash, spread(cfg))
              for r in results}
    bench = cfg["indices"][results[0].code]["benchmark"]
    start = min(r.levels.index[0] for r in results)
    levels = {r.code: r.levels["TR"] for r in results}
    levels[bench] = aligned[bench].loc[start:].dropna()
    sub = robustness.subperiod_table(levels, cash)
    etf_rel, etf_stats = None, None
    vendor = m.get("vendor")
    if vendor is not None and "NDX_ETF" in vendor.columns and vendor["NDX_ETF"].notna().any():
        etf = vendor["NDX_ETF"].reindex(m["calendar"])
        etf, _ = clean.repair_spikes(etf.to_frame(), cfg["oversight"]["jump_abs"],
                                     cfg["oversight"]["repair_max_days"], cfg["oversight"]["repair_tol"])
        etf_s = etf.iloc[:, 0].ffill(limit=3)
        overlap = pd.concat([etf_s, aligned["NDX"]], axis=1).dropna()
        if len(overlap) >= 252:
            etf_rel, etf_stats = robustness.etf_vs_underlying(etf_s, aligned["NDX"])
            etf_rel.to_csv(out / "etf_vs_underlying.csv")
        else:
            print(f"[WARN] ETF vs underlying skipped: only {len(overlap)} overlapping days")
    for code, t in tables.items():
        t.to_csv(out / f"{code}_robustness.csv")
    sub.to_csv(out / "subperiods.csv")
    report.robustness_report(tables, sub, etf_rel, etf_stats, out / "robustness.pdf",
                             synthetic=m["synthetic"])
    return tables, sub, etf_stats


def cmd_options(cfg, args):
    m = prepare(cfg, args.synthetic)
    out = out_dir(args.synthetic)
    out.mkdir(parents=True, exist_ok=True)
    results = [calculate_index(code, spec, m["aligned"], m["cash"], spread(cfg)) for code, spec in cfg["indices"].items()]
    cost, snap, stats = run_options(cfg, m, results, out)
    print("ATMF call cost through time (% notional):")
    print((cost.describe().loc[["mean", "std", "min", "max"]] * 100).round(2).to_string())
    print("\nToday's prices per 100 notional:")
    print(snap.round(3).to_string())
    print("\nHedging study:")
    print(stats.round(4).to_string())


def main():
    p = argparse.ArgumentParser(description="AMRIP index layer")
    sub = p.add_subparsers(dest="cmd", required=True)
    sub.add_parser("download")
    b = sub.add_parser("build")
    b.add_argument("--synthetic", action="store_true")
    o = sub.add_parser("oversight")
    o.add_argument("--date")
    o.add_argument("--synthetic", action="store_true")
    sh = sub.add_parser("shadow")
    sh.add_argument("--synthetic", action="store_true")
    a = sub.add_parser("amend", help="impact of a methodology change + draft amendment note")
    a.add_argument("index")
    a.add_argument("--set", action="append", help="param=value, e.g. cost_bps=8 or params.target_vol=0.1")
    a.add_argument("--drop-asset", action="append")
    a.add_argument("--add-asset", action="append")
    a.add_argument("--reason", required=True)
    a.add_argument("--synthetic", action="store_true")
    op = sub.add_parser("options", help="price options on the indices, Greeks, hedging study")
    op.add_argument("--synthetic", action="store_true")
    args = p.parse_args()
    cfg = load_config()
    {"download": cmd_download, "build": cmd_build, "oversight": cmd_oversight,
     "shadow": cmd_shadow, "amend": cmd_amend,
     "options": cmd_options}[args.cmd](cfg, args)


if __name__ == "__main__":
    main()
