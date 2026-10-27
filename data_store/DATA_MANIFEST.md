# AMRIP Data Manifest

Generated (UTC): 2026-10-27T20:28:36+00:00
Data source: yfinance (no API key required)
Analysis start: 2010-01-01

## Integrity notes

- All series are market prices => POINT-IN-TIME by construction. No revisions, so the vintage/lookahead problem does not arise.
- Regime engine is MARKET-BASED (VIX, term spread, USD, crude, copper, credit) not macroeconomic; CPI/GDP/PMI are unavailable on yfinance and listed as known gaps.
- Equity index PR series understate total return; TR proxies (SP500_TR, NIFTY50_TR) preferred downstream.
- BTC history begins 2014-09; crypto-inclusive portfolios have a shorter effective common window. No backfill applied.
- Indian government-bond data is a gap on yfinance; US FI via ETFs.

## Price series

| label | ticker | asset_class | currency | return_type | coverage | note |
| --- | --- | --- | --- | --- | --- | --- |
| NIFTY50_PR | ^NSEI | equity_index | INR | price | 2010-01-04 -> 2026-10-26 (4129) | Nifty 50 price return (no dividends) |
| SP500_PR | ^GSPC | equity_index | USD | price | 2010-01-04 -> 2026-10-27 (4230) | S&P 500 price return (no dividends) |
| SP500_TR | ^SP500TR | equity_index | USD | total | 2010-01-04 -> 2026-10-27 (4230) | S&P 500 total return index |
| NIFTY50_TR | NIFTYBEES.NS | equity_index | INR | total | 2010-01-04 -> 2026-10-26 (4148) | Nippon Nifty 50 ETF, adj close as TR proxy |
| UST_7_10Y | IEF | fixed_income | USD | total | 2010-01-04 -> 2026-10-27 (4230) | iShares 7-10Y Treasury ETF |
| UST_20Y_PLUS | TLT | fixed_income | USD | total | 2010-01-04 -> 2026-10-27 (4230) | iShares 20+Y Treasury ETF |
| US_AGG_BOND | AGG | fixed_income | USD | total | 2010-01-04 -> 2026-10-27 (4230) | iShares Core US Aggregate Bond ETF |
| GOLD | GLD | alternative | USD | total | 2010-01-04 -> 2026-10-27 (4230) | SPDR Gold Shares ETF (since 2004) |
| SILVER | SLV | alternative | USD | total | 2010-01-04 -> 2026-10-27 (4230) | iShares Silver Trust ETF (since 2006) |
| BITCOIN | BTC-USD | alternative | USD | total | 2014-09-17 -> 2026-10-27 (4424) | BTC/USD, history begins 2014-09 ONLY |
| USDINR | INR=X | fx | INR | rate | 2010-01-01 -> 2026-10-27 (4378) | USD/INR spot, for base-currency translation |

## Market factors (regime engine inputs)

| label | ticker | role | vintage_status | coverage | note |
| --- | --- | --- | --- | --- | --- |
| VIX | ^VIX | risk | market price (no revisions) | 2010-01-04 -> 2026-10-27 (4232) | CBOE volatility index; risk-on/off |
| US_10Y | ^TNX | rates | market price (no revisions) | 2010-01-04 -> 2026-10-27 (4228) | 10Y Treasury yield (CBOE index) |
| US_3M | ^IRX | short_rate | market price (no revisions) | 2010-01-04 -> 2026-10-27 (4228) | 13-week T-bill yield; also USD risk-free proxy |
| US_5Y | ^FVX | rates | market price (no revisions) | 2010-01-04 -> 2026-10-27 (4228) | 5Y Treasury yield (CBOE index) |
| US_30Y | ^TYX | rates | market price (no revisions) | 2010-01-04 -> 2026-10-27 (4228) | 30Y Treasury yield (CBOE index) |
| USD_IDX | DX-Y.NYB | usd_strength | market price (no revisions) | 2010-01-04 -> 2026-10-27 (4231) | ICE US Dollar Index (DXY) |
| WTI_CRUDE | CL=F | commodity | market price (no revisions) | 2010-01-04 -> 2026-10-27 (4230) | WTI crude futures, front month |
| COPPER | HG=F | growth | market price (no revisions) | 2010-01-04 -> 2026-10-27 (4230) | Copper futures; growth proxy (Dr Copper) |
| GOLD_F | GC=F | safe_haven | market price (no revisions) | 2010-01-04 -> 2026-10-27 (4230) | Gold futures, front month |
| HY_CREDIT | HYG | credit | market price (no revisions) | 2010-01-04 -> 2026-10-27 (4230) | High-yield corp bond ETF |
| IG_CREDIT | LQD | credit | market price (no revisions) | 2010-01-04 -> 2026-10-27 (4230) | IG corp bond ETF; HY-vs-IG spread => credit stress |

## Derived factors (computed in Module 3)

- **TERM_SPREAD**: US_10Y minus US_3M; classic recession/curve-inversion signal.
- **CREDIT_STRESS**: HY vs IG relative performance; widening => crisis/risk-off.

## Known gaps (deliberate, documented)

- **INDIA_GSEC** (price): No clean Indian government-bond series on yfinance. Indian fixed income is a gap in yfinance-only mode; US FI covered by IEF/TLT/AGG. CMT-bond construction code retained but off.
- **CPI / INFLATION** (macro): Not on yfinance. Proxied indirectly by crude/copper and the yield curve. No true inflation statistic available.
- **GDP / GROWTH** (macro): Not on yfinance. Proxied by copper (Dr Copper) and credit.
- **PMI** (macro): Not on yfinance.
- **POLICY_RATE** (macro): Fed funds / RBI repo not on yfinance; US_3M T-bill yield (^IRX) is the market short-rate proxy.
- **INDIA_MACRO** (macro): India CPI/repo/PMI/GDP unavailable via yfinance.
