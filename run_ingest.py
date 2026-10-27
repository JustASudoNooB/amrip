"""
AMRIP Phase 1 ingestion entry point (yfinance only, no API key).

Usage:
    python run_ingest.py            # fetch prices + market factors, build manifest
    python run_ingest.py --prices   # prices only
    python run_ingest.py --factors  # market factors only

This is the Data Gate. Read data_store/DATA_MANIFEST.md and accept its
limitations before building anything downstream.
"""
from __future__ import annotations
import argparse

from data import prices, market, manifest as manifest_mod


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--prices", action="store_true", help="fetch prices only")
    ap.add_argument("--factors", action="store_true", help="fetch market factors only")
    args = ap.parse_args()

    do_prices = args.prices or not (args.prices or args.factors)
    do_factors = args.factors or not (args.prices or args.factors)

    price_map, factor_map = {}, {}

    if do_prices:
        print("\n=== PRICES (yfinance) ===")
        price_map = prices.fetch_all()
        frame = prices.to_frame(price_map)
        if not frame.empty:
            prices.save(frame)
        else:
            print("[WARN] no price data fetched.")

    if do_factors:
        print("\n=== MARKET FACTORS (yfinance) ===")
        factor_map = market.fetch_all()
        market.save(factor_map)

    print("\n=== MANIFEST ===")
    m = manifest_mod.build(price_map, factor_map)
    manifest_mod.write(m)
    print("\nDone. Read data_store/DATA_MANIFEST.md before building anything else.")


if __name__ == "__main__":
    main()
