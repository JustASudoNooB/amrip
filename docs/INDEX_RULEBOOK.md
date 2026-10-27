# Index Rulebook

**Multi-Asset Vol-Target Index (MAVT)** and **Cross-Asset Momentum Index (XMOM)**

Version 1.1 | Index Calculation Agent: AMRIP index layer (`indexing/`) | Currency: INR

This document is the methodology for both indices. The machine-readable copy of every parameter is `indexing/indices.yaml`; where the two disagree, this document governs and the configuration is corrected (Section 9).

---

## 1. Overview

| | MAVT | XMOM |
|---|---|---|
| Objective | Diversified multi-asset exposure held at a constant 8% annualised volatility | Hold the two strongest assets by 12-1 month momentum, cash when trends are negative |
| Constituents | NIFTY, NDX, GOLD, GSEC (Section 3) | Same |
| Rebalance | Monthly, plus daily volatility control (Section 4.1) | Monthly |
| Versions | Total Return (TR) and Excess Return (ER) | TR and ER |
| Base level | 100 on the first Execution Date | 100 on the first Execution Date |
| Rebalance cost | Per constituent, 3-25 bps x turnover (Section 8) | Same |
| Index fee | 50 bps p.a., accrued daily | 50 bps p.a., accrued daily |

Both indices are simulated before any live date. Simulated performance carries the limitations described in Section 10.

## 2. Definitions

- **Index Business Day**: a weekday on which the Calendar Asset (NIFTY) has an official closing price. NSE trading holidays are therefore excluded automatically.
- **Signal Date** (*s*): the first Index Business Day of each calendar month.
- **Execution Date** (*e*): the Index Business Day falling `execution_lag` (= 1) Index Business Days after the Signal Date. Target weights computed on *s* are traded at the closing prices of *e*.
- **Closing Price** *P<sub>i,t</sub>*: dividend- and split-adjusted closing price of constituent *i* on day *t*, in INR. For NDX, the Nasdaq-100 Total Return level at the last US close before the NSE close on *t*, multiplied by USD/INR at the last close before *t*.
- **Cash Rate** *ρ<sub>t</sub>*: RBI policy repo rate in force on *t* (`data_store/index/rbi_repo_rate.csv`, from MPC decision dates), as a proxy for the INR overnight rate.
- **Day-count fraction** *δ<sub>t</sub>*: calendar days between *t-1* and *t*, divided by 365 (ACT/365).
- **Exposure**: the sum of constituent weights. Exposure above 100% is financed by borrowing at the Cash Rate plus a **Borrowing Spread** of 1.50% p.a.

## 3. Constituents and data

| Code | Instrument | Asset class | Role |
|---|---|---|---|
| NIFTY | Nifty 50 ETF (NIFTYBEES) | Indian equity | Domestic equity |
| NDX | Nasdaq-100 Total Return index (^XNDX) in INR; fallback Nasdaq-100 price index (^NDX) if ^XNDX history is unavailable | US equity | Foreign equity, carries USD/INR |
| GOLD | Gold ETF (GOLDBEES) | Commodity | Diversifier |
| GSEC | 10Y G-Sec ETF (SETF10GILT) | Rates | Duration |

**Why the NDX underlying and not the listed ETF.** MON100 is the INR-listed Nasdaq-100 ETF, but its price can move away from its NAV: when India's overseas-investment limit stopped new units in 2022-24, it traded at a premium. Referencing the index removes premium moves and ETF expenses from index returns. The size of the gap is reported on every build (`outputs/index/robustness.pdf`). US closes and the USD/INR rate are taken from the previous day because the US market closes after the NSE.

**Eligibility start dates.** A constituent may be given an eligibility start date when its early price history is unreliable. GSEC (SETF10GILT) is eligible from 1 January 2021: its 2016-2020 prints include repeated one-day moves of 15-27% that revert, and long runs of unchanged closes, which are not plausible for a 10-year gilt and point to illiquid early trading. Before the start date the constituent is treated as having no price.

A constituent is **eligible** on a Signal Date only if it has a valid Closing Price on every Index Business Day of the look-back window. Ineligible constituents receive zero weight and the rule is applied to the remaining eligible set.

## 4. Weighting rules

### 4.1 MAVT: inverse volatility with a volatility target

On each Signal Date *s*, using the last *L* = 63 daily log returns up to and including *s*:

1. Annualised volatility of each eligible constituent: *σ<sub>i</sub>* = stdev(*r<sub>i</sub>*) x √252.
2. Raw weight *a<sub>i</sub>* ∝ 1 / *σ<sub>i</sub>*, normalised to sum to 1.
3. **Concentration cap**: any *a<sub>i</sub>* above 60% is set to 60% and the excess is redistributed to the uncapped constituents pro rata, repeated until no weight exceeds the cap.
4. Ex-ante portfolio volatility: *σ<sub>p</sub>* = max(√(*a*' Σ<sub>63</sub> *a*), √(*a*' Σ<sub>21</sub> *a*)), where Σ<sub>L</sub> is the annualised sample covariance matrix over the last *L* days. Taking the larger estimate cuts exposure quickly when volatility rises and restores it slowly.
5. **Scaling factor**: *k* = min(8% / *σ<sub>p</sub>*, 150%).
6. Target weight *w\*<sub>i</sub>* = *k* x *a<sub>i</sub>*. The remainder 1 − Σ*w\*<sub>i</sub>* is held in cash (negative = borrowed).

The 60% cap applies before scaling, so a single constituent's post-scaling weight can reach 60% x 1.5 = 90%. Exposure never exceeds 150% on an Execution Date; between rebalances it can drift.

**Daily volatility control.** On every Index Business Day that is not followed by a monthly Execution Date, the ex-ante volatility of the current relative composition (*w<sub>t</sub>* / Σ*w<sub>t</sub>*) is re-estimated as in step 4. If the exposure that would hit 8%, capped at 150%, differs from the current exposure by more than 10% (relative), the index trades to it at the next close. Relative weights are unchanged; only exposure moves. This limits the lag of a monthly-only rule when volatility jumps within a month (for example March 2020).

### 4.2 XMOM: 12-1 month momentum with an absolute filter

On each Signal Date *s*:

1. Momentum score *M<sub>i</sub>* = *P<sub>i, s−21</sub>* / *P<sub>i, s−252</sub>* − 1 (index-day offsets). The most recent month is skipped to avoid short-term reversal.
2. Select the 2 constituents with the highest *M<sub>i</sub>*.
3. **Absolute filter**: a selected constituent with *M<sub>i</sub>* ≤ 0 is replaced by cash.
4. Each selected constituent receives 50%; a filtered-out slot is held in cash.

## 5. Index calculation

Let *w<sub>i,t</sub>* and *w<sub>c,t</sub>* be the end-of-day weights of constituent *i* and cash after any rebalance on *t*, and *r<sub>i,t</sub>* = *P<sub>i,t</sub>* / *P<sub>i,t−1</sub>* − 1.

**Gross return**

*G<sub>t</sub>* = Σ<sub>i</sub> *w<sub>i,t−1</sub> r<sub>i,t</sub>* + *w<sub>c,t−1</sub> (ρ<sub>t−1</sub> + s 1[w<sub>c,t−1</sub> < 0]) δ<sub>t</sub>*, where *s* is the Borrowing Spread

**Net of fee**

*R<sub>t</sub>* = *G<sub>t</sub>* − *f δ<sub>t</sub>*, with *f* = 0.50%

**Weight drift** (applied every day before any rebalance)

*w̃<sub>i,t</sub>* = *w<sub>i,t−1</sub>* (1 + *r<sub>i,t</sub>*) / (1 + *G<sub>t</sub>*), and likewise for cash.

**Rebalance cost** (Execution Dates only)

*C<sub>t</sub>* = Σ<sub>i</sub> *κ<sub>i</sub>* | *w\*<sub>i</sub>* − *w̃<sub>i,t</sub>* |, with *κ<sub>i</sub>* from Section 8. On days without a trade *C<sub>t</sub>* = 0.

**Total Return level**

*TR<sub>t</sub>* = *TR<sub>t−1</sub>* (1 + *R<sub>t</sub>*) (1 − *C<sub>t</sub>*)

**Excess Return level**

*ER<sub>t</sub>* = *ER<sub>t−1</sub>* (1 + *TR<sub>t</sub>*/*TR<sub>t−1</sub>* − 1 − *ρ<sub>t−1</sub> δ<sub>t</sub>*)

The ER version removes the cash return, so it represents the return available above funding. This is the version usually referenced in swaps and options on the index.

**Daily reconciliation**: index return = Σ asset contributions + cash + fee + cost, to machine precision. The Calculation Agent checks this every day (Section 7).

## 6. Rebalancing and calendar

- Signal and Execution Dates are fixed by Section 2. No discretionary rebalance is permitted.
- If the Execution Date would fall after the last available Index Business Day, the rebalance is deferred until it can be executed.
- No rebalance cost is charged on the launch date.

## 7. Data errors and market disruption

The Calculation Agent runs the oversight module (`run_index.py oversight`) before publishing each day's level. Exceptions are classed:

| Check | Severity | Action |
|---|---|---|
| Constituent returns no data at all | CRITICAL | Do not publish; verify ticker or vendor |
| Missing print on an Index Business Day, ≤ 3 days | INFO | Carry previous Closing Price |
| Missing print beyond 3 days | CRITICAL | Constituent return set to 0; Market Disruption Event review |
| Close unchanged for more than 3 consecutive days | WARN | Confirm the instrument is trading |
| Daily move > 15% or > 6 rolling sigma | WARN | Check for corporate action or bad tick |
| Unexplained weekend date or print on a listed NSE holiday | WARN | Excluded from calendar automatically; raise with vendor or correct the holiday file |
| Bar on a special session (Diwali muhurat, Saturday budget session, DR test session) | INFO | Excluded from calendar by design |
| Print that jumps > 15% and reverts within 5 days (vendor scale error, e.g. missing split adjustment) | INFO | Prints removed, previous close carried, repair logged |
| Weights (incl. cash) do not sum to 100% | CRITICAL | Halt publication |
| Target exposure above leverage cap | CRITICAL | Halt rebalance |
| Index return ≠ sum of contributions | CRITICAL | Halt publication; recalculate |
| Rebalance date not an Index Business Day | CRITICAL | Re-derive schedule |
| Shadow recalculation differs from published level by more than 1e-8 | CRITICAL | Halt publication; reconcile from the first break date |

The holiday list (`data_store/index/nse_holidays.csv`) is generated by `scripts/make_nse_holidays.py` from the XNSE exchange calendar plus overrides taken from NSE holiday circulars. It is reviewed when NSE publishes the next year's list.

**Shadow calculation.** After each build, `indexing/shadow.py` recomputes both levels independently in holdings form (units and cash balance) from the published target weights and raw prices. It shares no state with the production calculation, so it catches errors in the weight-drift logic, wrong execution dates and edited output files.

## 8. Costs and fees

| Constituent | Cost per unit of one-way turnover | Basis |
|---|---|---|
| NIFTY | 3 bps | Most liquid NSE ETF; Nifty futures available |
| NDX | 20 bps | Hedged through MON100 or offshore futures plus FX; wider spreads |
| GOLD | 10 bps | Liquid gold ETF |
| GSEC | 25 bps | Thin trading in the G-Sec ETF |

The rebalance cost models bid-ask spread and market impact of trading the hedge. The index fee is a running deduction accrued daily on an ACT/365 basis. Both reduce the TR and ER levels and are shown as separate lines in the return attribution.

## 9. Methodology changes

Changes to any parameter, constituent or rule are recorded below with the effective date, the reason and the impact on the historical simulation. Minor changes (a cost or fee level, a replacement data source) are made by amendment; changes to the strategy objective require a new index.

| Version | Effective | Change | Reason |
|---|---|---|---|
| 1.0 | Launch | Initial methodology | n/a |
| 1.1 | Launch | NDX references the Nasdaq-100 TR index in INR instead of MON100; per-constituent costs; repo-rate cash with a borrowing spread; daily volatility control and 21-day vol estimate for MAVT; GSEC eligible from 2021 | First run on vendor data: ETF premium in MON100, flat costs and flat cash rate unrealistic, monthly-only vol control lagged in March 2020 |

*Example of a minor amendment in the required format:*
> **v1.1 (proposed).** Section 8: GSEC rebalance cost raised from 25 bps to 35 bps of turnover. Reason: wider observed spreads on SETF10GILT. Impact on simulated history: reported in the amendment note alongside the before/after statistics produced by `run_index.py amend`.

## 10. Risk factors and limitations

- **Simulated history and constituent choice.** Levels before launch are back-calculated. The constituents were chosen in 2026, after Nasdaq-100 and gold had performed strongly; the leave-one-out table in `robustness.pdf` shows how much each constituent contributes, and results without NDX are far weaker.
- **Data.** NIFTY, GOLD and GSEC are vendor-adjusted ETF closes, not official index levels, so ETF tracking error and expenses remain in those constituents.
- **Cash rate.** The repo rate is a proxy for overnight funding; actual funding for a leveraged ETF position would cost more, partly reflected in the Borrowing Spread.
- **Volatility targeting** reacts with a lag: a sudden shock hits before exposure is cut, and exposure stays low after volatility has passed.
- **Leverage.** MAVT can borrow up to 50% of its value at the Cash Rate, which amplifies losses when constituents fall together.
- **Momentum** can whipsaw around turning points, paying turnover costs on both sides.
- **Currency.** NDX is unhedged; INR appreciation reduces its INR return.
- **NDX data source.** On the 27 Oct 2026 build Yahoo Finance returned a single row for ^XNDX, so NDX used the fallback ^NDX, a price index without dividends (about 0.6-0.8% a year). This understates NDX and both indices, and in `robustness.pdf` the MON100 gap over the underlying (+7.8% cumulative, 2012-2026) mostly reflects those missing dividends rather than ETF premium. `data_store/index/tickers_used.csv` records the ticker each build used.
