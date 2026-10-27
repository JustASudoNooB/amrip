# AMRIP index layer

Turns the AMRIP multi-asset backtester into rules-based indices: a written methodology, a daily calculation with costs and fees, checks before a level is published, an independent recalculation, client reporting, and pricing of options written on the indices.

Two indices in INR on Nifty 50 (NIFTYBEES), Nasdaq-100 Total Return (converted from USD), gold (GOLDBEES) and 10Y G-Secs (SETF10GILT):

- **MAVT**, Multi-Asset Vol-Target: inverse-volatility weights scaled to an 8% volatility target (daily control band), 150% exposure cap.
- **XMOM**, Cross-Asset Momentum: 12-1 month momentum, top two assets, cash when trends are negative.

Methodology: [`INDEX_RULEBOOK.md`](INDEX_RULEBOOK.md).

Sample output: [`samples/MAVT_factsheet.pdf`](samples/MAVT_factsheet.pdf), [`samples/XMOM_factsheet.pdf`](samples/XMOM_factsheet.pdf), [`samples/options_on_indices.pdf`](samples/options_on_indices.pdf), [`samples/robustness.pdf`](samples/robustness.pdf).

## Data issues found by the checks

The first run on Yahoo Finance data raised these, now handled and logged on every run:

- Missing split adjustments: NIFTYBEES (x10) and GOLDBEES (x100) on 19-20 Dec 2019, MON100 (x10) on 17-18 Jun 2021. Two-day prints at 1/10 or 1/100 of the true level, removed by `clean.py`.
- MON100 (the INR Nasdaq-100 ETF) moved away from its underlying when new units were halted in 2022-24. NDX now references the Nasdaq-100 TR index in INR; the ETF gap is reported in `robustness.pdf`. If Yahoo returns a stub for ^XNDX (it returned one row on 27 Oct 2026), the download falls back to the ^NDX price index and logs a warning; see rulebook section 10.
- SETF10GILT (10Y G-Sec ETF): one-day moves of 15-27% that revert, and 46 runs of unchanged closes in 2016-2020. Eligible from 2021 only (rulebook section 3).
- Vendor bars on six 2026 NSE holidays (copies of the prior close), Saturday Union Budget sessions (2015, 2025) and Diwali muhurat sessions: excluded from the index calendar.

## Components

| Module | What it does |
|---|---|
| `engine.py` | Daily TR and ER levels: weight drift, T+1 execution, turnover cost, ACT/365 fee and funding |
| `clean.py` | Logged repairs before calculation: vendor scale errors (spike-and-revert), constituent eligibility dates |
| `oversight.py` | Exception log before publication: dead tickers, stale prices, jumps, fill gaps, weekend/holiday/muhurat prints, weight and leverage breaches, attribution breaks |
| `shadow.py` | Independent holdings-based recalculation from published files; reports breaks |
| `amend.py` | Impact of a methodology change (cost, parameter, universe) and a drafted amendment note |
| `robustness.py` | Leave-one-constituent-out, sub-periods, Sharpe intervals, cost/leverage/vol-control sensitivity, ETF vs underlying |
| `analytics.py`, `stress.py` | Statistics, daily attribution reconciled to the index return, historical and hypothetical stress |
| `options.py` | Vanillas, digitals (with skew), range accruals on the indices; Greeks through expiry; delta-hedging study |
| `report.py` | 3-page factsheet per index and a 2-page options report (PDF), CSV pack |
| `scripts/make_nse_holidays.py` | NSE holiday and muhurat-session files, 2012-2026 |

## Run

```bash
pip install -r requirements.txt
python run_index.py download        # adjusted closes -> data_store/index/prices.csv (via AMRIP data/prices.py)
python run_index.py build           # indices, oversight, shadow check, options, reports -> outputs/index/
python run_index.py oversight       # exceptions for the latest day
python run_index.py amend MAVT --set cost_bps=8 --reason "wider G-Sec ETF spreads"
python -m pytest -q                 # 30 tests
```

`--synthetic` on any command runs the same pipeline on simulated prices (outputs in `outputs/index_synthetic/`, every page watermarked). Use it for testing only.

## Limitations

Rulebook section 10: constituents chosen with hindsight (see the leave-one-out table), ETF closes standing in for official index levels for three constituents, repo rate as a funding proxy, back-calculated history. Option prices use trailing realised volatility as the pricing vol, because MAVT has no listed options; real quotes would include an implied-vol premium and a full smile.
