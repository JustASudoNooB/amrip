"""
AMRIP configuration: asset universe, market factors, windows, paths.

DATA SOURCE: yfinance only. No API key required. Every series is a market
price, which means it is inherently POINT-IN-TIME (no revisions, no vintage
problem). The tradeoff: no true macro statistics (CPI/GDP/PMI are not on
yfinance), so the regime engine is MARKET-BASED, not macroeconomic. This is
a deliberate, documented design choice. Read the Data Integrity Charter
(spec Section 1) before changing anything here.
"""
from pathlib import Path

# ----------------------------------------------------------------------
# Paths
# ----------------------------------------------------------------------
ROOT = Path(__file__).resolve().parent
DATA_DIR = ROOT / "data_store"
RAW_DIR = DATA_DIR / "raw"
PROCESSED_DIR = DATA_DIR / "processed"
MANIFEST_JSON = DATA_DIR / "data_manifest.json"
MANIFEST_MD = DATA_DIR / "DATA_MANIFEST.md"

for _d in (DATA_DIR, RAW_DIR, PROCESSED_DIR):
    _d.mkdir(parents=True, exist_ok=True)

# ----------------------------------------------------------------------
# Analysis window
# ----------------------------------------------------------------------
# Bitcoin (BTC-USD) begins 2014-09; crypto-inclusive portfolios have a
# SHORTER effective window. The manifest reports per-series coverage; no
# backfilling is ever applied.
ANALYSIS_START = "2010-01-01"
ANALYSIS_END = None  # None => today

# ----------------------------------------------------------------------
# Price universe (yfinance). auto_adjust=True => 'Close' is dividend/split
# adjusted (total-return proxy for dividend payers). Raw price indices
# (^GSPC/^NSEI) have no dividend reinvestment and understate equity total
# return by ~1.3-1.8 pct/yr; TR proxies (^SP500TR, NIFTYBEES) are preferred.
# ----------------------------------------------------------------------
PRICE_UNIVERSE = {
    # --- Equity, price-return indices (PR) ---
    "NIFTY50_PR":   dict(ticker="^NSEI",        asset_class="equity_index", currency="INR",
                         return_type="price",  note="Nifty 50 price return (no dividends)"),
    "SP500_PR":     dict(ticker="^GSPC",        asset_class="equity_index", currency="USD",
                         return_type="price",  note="S&P 500 price return (no dividends)"),
    # --- Equity, total-return proxies (TR) PREFERRED ---
    "SP500_TR":     dict(ticker="^SP500TR",     asset_class="equity_index", currency="USD",
                         return_type="total",  note="S&P 500 total return index"),
    "NIFTY50_TR":   dict(ticker="NIFTYBEES.NS", asset_class="equity_index", currency="INR",
                         return_type="total",  note="Nippon Nifty 50 ETF, adj close as TR proxy"),
    # --- Fixed income (US Treasury / aggregate ETFs, TR via adj close) ---
    "UST_7_10Y":    dict(ticker="IEF",  asset_class="fixed_income", currency="USD",
                         return_type="total", note="iShares 7-10Y Treasury ETF"),
    "UST_20Y_PLUS": dict(ticker="TLT",  asset_class="fixed_income", currency="USD",
                         return_type="total", note="iShares 20+Y Treasury ETF"),
    "US_AGG_BOND":  dict(ticker="AGG",  asset_class="fixed_income", currency="USD",
                         return_type="total", note="iShares Core US Aggregate Bond ETF"),
    # --- Alternatives ---
    "GOLD":         dict(ticker="GLD",  asset_class="alternative",  currency="USD",
                         return_type="total", note="SPDR Gold Shares ETF (since 2004)"),
    "SILVER":       dict(ticker="SLV",  asset_class="alternative",  currency="USD",
                         return_type="total", note="iShares Silver Trust ETF (since 2006)"),
    "BITCOIN":      dict(ticker="BTC-USD", asset_class="alternative", currency="USD",
                         return_type="total", note="BTC/USD, history begins 2014-09 ONLY"),
    # --- FX (translator, not an investable asset) ---
    "USDINR":       dict(ticker="INR=X", asset_class="fx", currency="INR",
                         return_type="rate", note="USD/INR spot, for base-currency translation"),
}

# ----------------------------------------------------------------------
# Market factor universe (yfinance) for the MARKET-BASED regime engine.
# All are market prices => point-in-time, no revisions, no vintage problem.
# Yield indices (^TNX/^IRX/^FVX/^TYX) are auto-rescaled to percent on ingest
# (Yahoo sometimes quotes them at 10x). rescale_yield flags those.
# ----------------------------------------------------------------------
MARKET_FACTORS = {
    "VIX":       dict(ticker="^VIX",      role="risk",         rescale_yield=False,
                      note="CBOE volatility index; risk-on/off"),
    "US_10Y":    dict(ticker="^TNX",      role="rates",        rescale_yield=True,
                      note="10Y Treasury yield (CBOE index)"),
    "US_3M":     dict(ticker="^IRX",      role="short_rate",   rescale_yield=True,
                      note="13-week T-bill yield; also USD risk-free proxy"),
    "US_5Y":     dict(ticker="^FVX",      role="rates",        rescale_yield=True,
                      note="5Y Treasury yield (CBOE index)"),
    "US_30Y":    dict(ticker="^TYX",      role="rates",        rescale_yield=True,
                      note="30Y Treasury yield (CBOE index)"),
    "USD_IDX":   dict(ticker="DX-Y.NYB",  role="usd_strength", rescale_yield=False,
                      note="ICE US Dollar Index (DXY)"),
    "WTI_CRUDE": dict(ticker="CL=F",      role="commodity",    rescale_yield=False,
                      note="WTI crude futures, front month"),
    "COPPER":    dict(ticker="HG=F",      role="growth",       rescale_yield=False,
                      note="Copper futures; growth proxy (Dr Copper)"),
    "GOLD_F":    dict(ticker="GC=F",      role="safe_haven",   rescale_yield=False,
                      note="Gold futures, front month"),
    "HY_CREDIT": dict(ticker="HYG",       role="credit",       rescale_yield=False,
                      note="High-yield corp bond ETF"),
    "IG_CREDIT": dict(ticker="LQD",       role="credit",       rescale_yield=False,
                      note="IG corp bond ETF; HY-vs-IG spread => credit stress"),
}

# Derived factors the regime engine (Module 3) will COMPUTE from the above
# (documented here so the design intent is explicit, not hidden in code):
#   TERM_SPREAD   = US_10Y - US_3M      (yield-curve slope; recession signal)
#   CREDIT_STRESS = f(HY_CREDIT, IG_CREDIT)  (HY underperformance vs IG)
DERIVED_FACTORS = {
    "TERM_SPREAD": "US_10Y minus US_3M; classic recession/curve-inversion signal.",
    "CREDIT_STRESS": "HY vs IG relative performance; widening => crisis/risk-off.",
}

# Risk-free proxy: US 3M T-bill yield (US_3M / ^IRX) is the market RF.
RISK_FREE = {
    "USD_RF": dict(factor="US_3M", note="13-week T-bill yield (from MARKET_FACTORS)"),
    # INR risk-free has no clean yfinance source; use a documented constant in
    # the analytics layer (RF_ANNUAL in run_analyze.py) when base=INR.
}

# ----------------------------------------------------------------------
# Known data gaps under a yfinance-only sourcing decision (documented,
# deliberate, not forgotten). These are the honest limitations.
# ----------------------------------------------------------------------
KNOWN_PRICE_GAPS = {
    "INDIA_GSEC": "No clean Indian government-bond series on yfinance. Indian "
                  "fixed income is a gap in yfinance-only mode; US FI covered "
                  "by IEF/TLT/AGG. CMT-bond construction code retained but off.",
}
KNOWN_MACRO_GAPS = {
    "CPI / INFLATION": "Not on yfinance. Proxied indirectly by crude/copper and "
                       "the yield curve. No true inflation statistic available.",
    "GDP / GROWTH":    "Not on yfinance. Proxied by copper (Dr Copper) and credit.",
    "PMI":             "Not on yfinance.",
    "POLICY_RATE":     "Fed funds / RBI repo not on yfinance; US_3M T-bill yield "
                       "(^IRX) is the market short-rate proxy.",
    "INDIA_MACRO":     "India CPI/repo/PMI/GDP unavailable via yfinance.",
}
