"""
The Data Manifest: documents every series so data integrity is auditable.

Under yfinance-only sourcing the headline integrity story flips: market data
is inherently point-in-time (no revisions), so there is NO vintage/lookahead
risk. The honest cost is the absence of true macro statistics, recorded in
known_gaps.
"""
from __future__ import annotations
import json
from datetime import datetime, timezone

from config import (PRICE_UNIVERSE, MARKET_FACTORS, DERIVED_FACTORS,
                    KNOWN_PRICE_GAPS, KNOWN_MACRO_GAPS, ANALYSIS_START,
                    MANIFEST_JSON, MANIFEST_MD)
from utils.window import coverage


def build(price_map, factor_map) -> dict:
    now = datetime.now(timezone.utc).isoformat(timespec="seconds")
    manifest = {
        "generated_utc": now,
        "data_source": "yfinance (no API key required)",
        "analysis_start": ANALYSIS_START,
        "prices": [],
        "factors": [],
        "derived_factors": DERIVED_FACTORS,
        "known_gaps": {"prices": KNOWN_PRICE_GAPS, "macro": KNOWN_MACRO_GAPS},
        "integrity_notes": [
            "All series are market prices => POINT-IN-TIME by construction. "
            "No revisions, so the vintage/lookahead problem does not arise.",
            "Regime engine is MARKET-BASED (VIX, term spread, USD, crude, "
            "copper, credit) not macroeconomic; CPI/GDP/PMI are unavailable on "
            "yfinance and listed as known gaps.",
            "Equity index PR series understate total return; TR proxies "
            "(SP500_TR, NIFTY50_TR) preferred downstream.",
            "BTC history begins 2014-09; crypto-inclusive portfolios have a "
            "shorter effective common window. No backfill applied.",
            "Indian government-bond data is a gap on yfinance; US FI via ETFs.",
        ],
    }

    for label, spec in PRICE_UNIVERSE.items():
        s = price_map.get(label)
        cov = coverage(s) if s is not None else dict(start=None, end=None, n_obs=0)
        manifest["prices"].append({
            "label": label, "ticker": spec["ticker"],
            "asset_class": spec["asset_class"], "currency": spec["currency"],
            "return_type": spec["return_type"], "source": "yfinance",
            "note": spec["note"], **cov,
        })

    for label, entry in factor_map.items():
        spec = entry["spec"]
        s = entry.get("series")
        cov = coverage(s) if s is not None else dict(start=None, end=None, n_obs=0)
        manifest["factors"].append({
            "label": label, "ticker": spec["ticker"], "role": spec["role"],
            "source": "yfinance", "point_in_time": True,
            "vintage_status": "market price (no revisions)",
            "note": spec["note"], **cov,
        })
    return manifest


def _md_table(rows, headers):
    line = "| " + " | ".join(headers) + " |"
    sep = "| " + " | ".join("---" for _ in headers) + " |"
    body = "\n".join("| " + " | ".join(str(r.get(h, "")) for h in headers) + " |" for r in rows)
    return "\n".join([line, sep, body])


def to_markdown(manifest: dict) -> str:
    md = ["# AMRIP Data Manifest", "",
          f"Generated (UTC): {manifest['generated_utc']}",
          f"Data source: {manifest['data_source']}",
          f"Analysis start: {manifest['analysis_start']}", "",
          "## Integrity notes", ""]
    md += [f"- {n}" for n in manifest["integrity_notes"]]
    md += ["", "## Price series", ""]
    md.append(_md_table(
        [{**p, "coverage": f"{p['start']} -> {p['end']} ({p['n_obs']})"} for p in manifest["prices"]],
        ["label", "ticker", "asset_class", "currency", "return_type", "coverage", "note"]))
    md += ["", "## Market factors (regime engine inputs)", ""]
    md.append(_md_table(
        [{**f, "coverage": f"{f['start']} -> {f['end']} ({f['n_obs']})"} for f in manifest["factors"]],
        ["label", "ticker", "role", "vintage_status", "coverage", "note"]))
    md += ["", "## Derived factors (computed in Module 3)", ""]
    for k, v in manifest["derived_factors"].items():
        md.append(f"- **{k}**: {v}")
    md += ["", "## Known gaps (deliberate, documented)", ""]
    for k, v in manifest["known_gaps"]["prices"].items():
        md.append(f"- **{k}** (price): {v}")
    for k, v in manifest["known_gaps"]["macro"].items():
        md.append(f"- **{k}** (macro): {v}")
    return "\n".join(md) + "\n"


def write(manifest: dict) -> None:
    MANIFEST_JSON.write_text(json.dumps(manifest, indent=2))
    MANIFEST_MD.write_text(to_markdown(manifest))
    print(f"[INFO] manifest -> {MANIFEST_JSON}")
    print(f"[INFO] manifest -> {MANIFEST_MD}")
