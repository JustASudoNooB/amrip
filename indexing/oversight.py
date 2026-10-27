"""Daily index oversight: data, calendar and calculation checks.

Every check returns rows of the exception log:
    date | scope | check | severity | detail
Severities: CRITICAL (index must not be published until resolved),
WARN (publish, but investigate), INFO.
"""
from __future__ import annotations

import numpy as np
import pandas as pd

COLUMNS = ["date", "scope", "check", "severity", "detail"]


def _row(date, scope, check, severity, detail):
    return {"date": pd.Timestamp(date).date() if date is not None else None,
            "scope": scope, "check": check, "severity": severity, "detail": detail}


# ---------------------------------------------------------------- data checks
def check_missing_series(raw: pd.DataFrame) -> list[dict]:
    rows = []
    for col in raw.columns:
        if raw[col].notna().sum() == 0:
            rows.append(_row(None, col, "missing_series", "CRITICAL",
                             "no data returned for this constituent (bad ticker or vendor outage)"))
    return rows


def check_stale(raw: pd.DataFrame, calendar: pd.DatetimeIndex, stale_days: int) -> list[dict]:
    rows = []
    px = raw.reindex(calendar)
    for col in px.columns:
        s = px[col].dropna()
        if s.empty:
            continue
        same = s.diff().eq(0)
        run = same.groupby((~same).cumsum()).cumsum()     # length of current unchanged run
        for date, n in run[run == stale_days].items():
            rows.append(_row(date, col, "stale_price", "WARN",
                             f"close unchanged for {stale_days + 1} consecutive index days ({s[date]:.4f})"))
    return rows


def check_gaps(raw: pd.DataFrame, calendar: pd.DatetimeIndex, filled: pd.DataFrame,
               aligned: pd.DataFrame) -> list[dict]:
    rows = []
    for col in filled.columns:
        for date in filled.index[filled[col]]:
            rows.append(_row(date, col, "forward_filled", "INFO",
                             "no print on an index business day; previous close carried"))
        first = raw[col].first_valid_index()
        if first is None:
            continue
        live = aligned.loc[aligned.index >= first, col]
        for date in live.index[live.isna()]:
            rows.append(_row(date, col, "gap_beyond_ffill_limit", "CRITICAL",
                             "missing print exceeds the forward-fill limit; return set to 0"))
    return rows


def check_jumps(aligned: pd.DataFrame, jump_sigma: float, jump_abs: float,
                window: int = 63) -> list[dict]:
    rows = []
    rets = aligned.pct_change()
    sigma = rets.rolling(window, min_periods=20).std().shift(1)
    for col in rets.columns:
        r, sd = rets[col], sigma[col]
        flag = (r.abs() > jump_abs) | (r.abs() > jump_sigma * sd)
        for date in r.index[flag.fillna(False)]:
            z = r[date] / sd[date] if sd[date] and not np.isnan(sd[date]) else np.nan
            rows.append(_row(date, col, "price_jump", "WARN",
                             f"daily return {r[date]:+.2%} ({z:+.1f} sigma); check for corporate action or bad tick"))
    return rows


def check_calendar(raw: pd.DataFrame, calendar_asset: str,
                   holidays: pd.DatetimeIndex | None,
                   special: pd.DatetimeIndex | None = None) -> list[dict]:
    rows = []
    special = special if special is not None else pd.DatetimeIndex([])
    weekend = raw.index[raw.index.dayofweek >= 5]
    for date in weekend:
        if date in special:
            rows.append(_row(date, "ALL", "special_session_print", "INFO",
                             "weekend special session bar (muhurat/budget/DR test); excluded from index calendar"))
        else:
            rows.append(_row(date, "ALL", "weekend_print", "WARN",
                             "vendor delivered an unexplained weekend date; excluded from index calendar"))
    if holidays is not None and len(holidays):
        prints = raw[calendar_asset].dropna().index
        for date in prints.intersection(holidays):
            if date in special:
                rows.append(_row(date, calendar_asset, "special_session_print", "INFO",
                                 "muhurat session bar on an exchange holiday; excluded from index calendar"))
            else:
                rows.append(_row(date, calendar_asset, "print_on_exchange_holiday", "WARN",
                                 "vendor bar on a listed NSE holiday (usually a copy of the prior close); excluded from index calendar"))
        weekdays = pd.bdate_range(prints.min(), prints.max())
        missing = weekdays.difference(prints).difference(holidays)
        for date in missing:
            rows.append(_row(date, calendar_asset, "missing_trading_day", "WARN",
                             "weekday absent from data but not in the holiday file"))
    return rows


# --------------------------------------------------------- calculation checks
def check_index(result, tolerance: float) -> list[dict]:
    rows = []
    code = result.code
    w = result.weights
    asset_cols = [c for c in w.columns if c != "CASH"]

    total = w.sum(axis=1)
    for date in total.index[(total - 1).abs() > 1e-6]:
        rows.append(_row(date, code, "weights_not_summing_to_one", "CRITICAL",
                         f"assets + cash = {total[date]:.8f}"))

    neg = (w[asset_cols] < -tolerance).any(axis=1)
    for date in neg.index[neg]:
        rows.append(_row(date, code, "negative_asset_weight", "CRITICAL",
                         "long-only index holds a negative position"))

    cap = result.spec["params"].get("max_leverage")
    if cap is not None:
        lev = w[asset_cols].sum(axis=1)
        tgt_lev = result.targets.sum(axis=1)
        for date in tgt_lev.index[tgt_lev > cap + tolerance]:
            rows.append(_row(date, code, "leverage_cap_breach", "CRITICAL",
                             f"target exposure {tgt_lev[date]:.4f} > cap {cap}"))
        drift = lev[lev > cap * 1.05]
        if len(drift):
            rows.append(_row(drift.index[-1], code, "leverage_drift", "WARN",
                             f"{len(drift)} days with drifted exposure >5% above cap (max {drift.max():.3f})"))

    recon = result.levels["TR"].pct_change().fillna(0) - result.contributions.sum(axis=1)
    bad = recon.abs() > 1e-10
    for date in recon.index[bad]:
        rows.append(_row(date, code, "attribution_break", "CRITICAL",
                         f"index return differs from sum of contributions by {recon[date]:.2e}"))

    exec_dates = result.rebalances.index
    off_cal = exec_dates.difference(result.levels.index)
    for date in off_cal:
        rows.append(_row(date, code, "rebalance_off_calendar", "CRITICAL",
                         "execution date is not an index business day"))

    if (result.levels <= 0).any().any():
        rows.append(_row(result.levels.index[-1], code, "non_positive_level", "CRITICAL",
                         "index level <= 0"))
    return rows


def run_oversight(raw, aligned, filled, calendar, results, cfg,
                  holidays: pd.DatetimeIndex | None = None,
                  special: pd.DatetimeIndex | None = None,
                  source: pd.DataFrame | None = None,
                  extra: list[dict] | None = None) -> pd.DataFrame:
    """raw = prices as delivered by the vendor; source = after logged repairs and
    eligibility dates (what the calculation uses before calendar alignment)."""
    source = raw if source is None else source
    o = cfg["oversight"]
    rows = []
    rows += check_missing_series(raw)
    rows += check_calendar(raw, cfg["data"]["calendar_asset"], holidays, special)
    rows += check_gaps(source, calendar, filled, aligned)
    rows += check_stale(raw, calendar, o["stale_days"])
    rows += check_jumps(aligned, o["jump_sigma"], o["jump_abs"])
    rows += list(extra or [])
    for res in results:
        rows += check_index(res, o["weight_tolerance"])
    log = pd.DataFrame(rows, columns=COLUMNS)
    order = {"CRITICAL": 0, "WARN": 1, "INFO": 2}
    return log.sort_values(["severity", "date"], key=lambda s: s.map(order) if s.name == "severity" else s,
                           na_position="first").reset_index(drop=True)


def summarise(log: pd.DataFrame) -> pd.DataFrame:
    if log.empty:
        return pd.DataFrame(columns=["severity", "check", "count"])
    return (log.groupby(["severity", "check"]).size().rename("count").reset_index()
            .sort_values(["severity", "count"], ascending=[True, False]))
