# AMRIP: Multi-Asset Index Platform

[![tests](https://github.com/JustASudoNooB/amrip/actions/workflows/tests.yml/badge.svg)](https://github.com/JustASudoNooB/amrip/actions/workflows/tests.yml)

[![First screen of the AMRIP site](docs/site.jpg)](https://justasudonoob.github.io/projects/#amrip)

**[Open the interactive version](https://justasudonoob.github.io/projects/#amrip)** or see [all twelve projects](https://justasudonoob.github.io/projects/).

Rules-based multi-asset index construction and portfolio backtesting in INR, on free market data (Yahoo Finance via yfinance, no API key). Two indices with a written rulebook, pre-publication data checks, an independent shadow recalculation, a methodology-change tool, and options analytics on the index levels.

Scope: asset-class allocation and index construction. Not fund selection (see MFRIP) or single-stock research (see EEIP).

## Results (simulated history, prices to 24 Dec 2026)

| | Period | CAGR | Vol | Sharpe (vs cash) | Max drawdown |
|---|---|---|---|---|---|
| MAVT (multi-asset vol target) | May 2012 to Dec 2026 | 10.3% | 7.8% | 0.53 | -11.2% |
| XMOM (cross-asset momentum) | Feb 2013 to Dec 2026 | 16.2% | 13.9% | 0.73 | -19.8% |
| Nifty 50 (NIFTYBEES proxy) | May 2012 to Dec 2026 | 12.4% | 14.7% | 0.43 | -36.3% |

Read before using these numbers (details in `docs/samples/robustness.pdf` and rulebook section 10):

- XMOM's worst fall is recent: -19.8% between 4 June and 23 November 2026, while it held only the Nasdaq-100 and gold.
- Results depend on the Nasdaq-100 constituent. Without it, MAVT falls to 7.4% CAGR (Sharpe 0.16) and XMOM to 7.2% (Sharpe 0.12).
- The Sharpe 95% interval (Lo 2002) for MAVT is -0.02 to 1.08; for XMOM 0.14 to 1.32.
- This build uses the Nasdaq-100 price index (^NDX) because Yahoo returned no ^XNDX history, so NDX returns exclude dividends.
- History is back-calculated, constituents were chosen in 2026, and NIFTY, GOLD and GSEC are ETF closes, not official index levels.

## Indices

- **MAVT**: inverse-volatility weights on Nifty 50, Nasdaq-100 (in INR), gold and 10Y G-Sec; scaled to an 8% vol target with a 150% exposure cap; monthly rebalance plus daily vol control (larger of 21d and 63d vol, trades at T+1 when target exposure moves more than 10%).
- **XMOM**: 12-1 month momentum, holds the top two assets equal weight, cash for any asset with negative momentum.

Both: per-asset transaction costs, 50 bp p.a. index fee (ACT/365), cash at the RBI repo rate by date, leverage funded at repo + 150 bp. Full methodology: `docs/INDEX_RULEBOOK.md`.

## Controls

- `indexing/oversight.py`: 16 checks before a level is published (dead tickers, stale prices, jumps, fill gaps, holiday/weekend/muhurat prints, weight and leverage breaches, attribution breaks). On Yahoo data these found unadjusted ETF splits (NIFTYBEES x10, GOLDBEES x100, MON100 x10), vendor bars on NSE holidays, and an erratic 2016-2020 G-Sec ETF history.
- `indexing/shadow.py`: independent holdings-based recalculation from the published files. Latest build: 0 breaks over 3,600 MAVT days and 3,413 XMOM days.
- `indexing/amend.py`: impact of a methodology change with a drafted amendment note, e.g. `python run_index.py amend MAVT --set cost_bps=8 --reason "..."`.
- 30 tests (`pytest`), including put-call parity, Greeks vs finite differences, and shadow-vs-engine reconciliation.

## Run

```bash
python -m venv .venv && source .venv/bin/activate   # Windows: .venv\Scripts\activate
pip install -r requirements.txt

python run_index.py download   # prices -> data_store/index/
python run_index.py build      # levels, checks, shadow calc, factsheets, robustness -> outputs/index/
python run_ingest.py           # Phase 1: multi-asset prices + market factors, data_store/DATA_MANIFEST.md
python run_analyze.py          # Phase 2: portfolio backtest + tearsheet -> outputs/
```

On Windows, `run_index_windows.bat` does setup, download, build and tests in one step. Sample outputs: `docs/samples/`.

## Layout

```
config.py, run_ingest.py, run_analyze.py   Phase 1-2: ingestion, data manifest, backtest CLI
data/            yfinance fetchers (prices, market factors), manifest
portfolio/       FX translation, constant-maturity bond constructor, drift-and-rebalance backtest with costs
analytics/       metrics (CAGR, Sharpe, Sortino, Calmar, drawdown, recovery), tearsheet
indexing/        index layer: engine, oversight, clean, shadow, amend, stress, robustness, options, reports
run_index.py     index layer CLI
docs/            INDEX_RULEBOOK.md, INDEX_LAYER.md, samples/
scripts/         NSE holiday and muhurat session files
tests/           pytest suite
```

## Data decisions

- yfinance only. Every series is a market price, so there are no data revisions and no vintage lookahead. The cost is no CPI, GDP or PMI.
- Total-return proxies where available (NIFTYBEES, ^SP500TR); no backfill of short histories.
- Indian G-Sec: the index layer uses the SBI 10-year G-Sec ETF, eligible from 2021. NSE changed its symbol from SETF10GILT to SBI10YGILT on 30 October 2026. The Phase 1 multi-asset universe has no G-Sec series.
- Where Yahoo had no price or a wrong one in November and December 2026, the build uses NSE's own closing price. NSE does not allow its data to be passed on, so those 24 values are not in this repository.
- US closes and USD/INR are lagged one day, since the US market closes after the NSE.

## Not built yet

- Daily risk engine: VaR/ES and dynamic correlations on the index portfolios.
- Market-based regime detection (VIX, term spread, USD, credit stress).

## Licence

The code is under the [MIT licence](LICENSE). Data and fonts made by others keep their own terms.
