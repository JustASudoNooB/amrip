"""Options on the indices: pricing, Greeks through expiry, and a hedging study.

Why this exists: a systematic index is usually sold to clients as the underlying
of a note or an option. A vol-target index keeps its volatility near a fixed
level, so options on it are cheaper and their cost is stable through time, and
a dealer hedging them faces less vol risk. This module measures those three
effects on MAVT against NIFTY.

Model: generalised Black-Scholes with cost of carry b (Haug's notation):
    call = S e^{(b-r)T} N(d1) - K e^{-rT} N(d2)
    d1 = (ln(S/K) + (b + sigma^2/2) T) / (sigma sqrt T),  d2 = d1 - sigma sqrt T
For a total-return underlying funded at the cash rate, b = r - fee.

Pricing volatility is the trailing 63-day realised volatility of each index.
There are no listed options on MAVT, so this is a proxy: real quotes would add
an implied-vs-realised premium and a smile. The smile's effect on digitals is
shown separately with an explicit skew assumption.
"""
from __future__ import annotations

import numpy as np
import pandas as pd
from scipy.stats import norm

TRADING_DAYS = 252


# ------------------------------------------------------------------ pricing
def _d1d2(S, K, T, r, b, sigma):
    sT = sigma * np.sqrt(T)
    d1 = (np.log(S / K) + (b + 0.5 * sigma**2) * T) / sT
    return d1, d1 - sT


def bsm(S, K, T, r, b, sigma, kind="call"):
    d1, d2 = _d1d2(S, K, T, r, b, sigma)
    carry, disc = np.exp((b - r) * T), np.exp(-r * T)
    if kind == "call":
        return S * carry * norm.cdf(d1) - K * disc * norm.cdf(d2)
    return K * disc * norm.cdf(-d2) - S * carry * norm.cdf(-d1)


def greeks(S, K, T, r, b, sigma, kind="call") -> dict:
    """Analytic delta, gamma, vega (per 1 vol point) and theta (per calendar day)."""
    d1, d2 = _d1d2(S, K, T, r, b, sigma)
    carry, disc = np.exp((b - r) * T), np.exp(-r * T)
    pdf = norm.pdf(d1)
    gamma = carry * pdf / (S * sigma * np.sqrt(T))
    vega = S * carry * pdf * np.sqrt(T) / 100
    if kind == "call":
        delta = carry * norm.cdf(d1)
        theta = (-S * carry * pdf * sigma / (2 * np.sqrt(T))
                 - (b - r) * S * carry * norm.cdf(d1) - r * K * disc * norm.cdf(d2))
    else:
        delta = carry * (norm.cdf(d1) - 1)
        theta = (-S * carry * pdf * sigma / (2 * np.sqrt(T))
                 + (b - r) * S * carry * norm.cdf(-d1) + r * K * disc * norm.cdf(-d2))
    return {"delta": delta, "gamma": gamma, "vega": vega, "theta": theta / 365}


def digital_call(S, K, T, r, b, sigma, skew: float = 0.0, payout: float = 1.0):
    """Cash-or-nothing call paying `payout` if S_T > K.

    With a smile sigma(K) = sigma_atm + skew * ln(K/F), the digital is minus the
    strike-derivative of the call price, which adds a vega term:
        D = e^{-rT} N(d2) - Vega_K * d sigma / dK,   d sigma/dK = skew / K
    Equity skew is negative, so the smile makes an upside digital more expensive.
    """
    F = S * np.exp(b * T)
    vol = sigma + skew * np.log(K / F)
    _, d2 = _d1d2(S, K, T, r, b, vol)
    flat = np.exp(-r * T) * norm.cdf(d2)
    d1 = d2 + vol * np.sqrt(T)
    vega_k = S * np.exp((b - r) * T) * norm.pdf(d1) * np.sqrt(T)
    return payout * (flat - vega_k * skew / K)


def range_accrual(S, lower, upper, T, r, b, sigma, coupon, notional=100.0,
                  days_per_year=TRADING_DAYS):
    """Note paying notional * coupon * T * (fraction of fixing days with lower <= S <= upper) at T.

    Each daily fixing is a pair of digitals:  P(L <= S_t <= U) = N(d2(L, t)) - N(d2(U, t)).
    """
    n = max(int(round(T * days_per_year)), 1)
    t = np.arange(1, n + 1) / days_per_year
    _, d2_l = _d1d2(S, lower, t, r, b, sigma)
    _, d2_u = _d1d2(S, upper, t, r, b, sigma)
    p_in = norm.cdf(d2_l) - norm.cdf(d2_u)
    value = notional * coupon * T * np.exp(-r * T) * p_in.mean()
    return float(value), p_in


def range_accrual_mc(S, lower, upper, T, r, b, sigma, coupon, notional=100.0,
                     n_paths=40_000, seed=11, days_per_year=TRADING_DAYS):
    """Monte Carlo check of range_accrual (antithetic GBM paths)."""
    rng = np.random.default_rng(seed)
    n = max(int(round(T * days_per_year)), 1)
    dt = 1 / days_per_year
    z = rng.standard_normal((n_paths // 2, n))
    z = np.vstack([z, -z])
    paths = S * np.exp(np.cumsum((b - 0.5 * sigma**2) * dt + sigma * np.sqrt(dt) * z, axis=1))
    frac = ((paths >= lower) & (paths <= upper)).mean(axis=1)
    pv = notional * coupon * T * np.exp(-r * T) * frac
    return float(pv.mean()), float(pv.std() / np.sqrt(len(pv)))


# ------------------------------------------------------------------ studies
def realised_vol(level: pd.Series, window: int) -> pd.Series:
    return np.log(level).diff().rolling(window).std() * np.sqrt(TRADING_DAYS)


def option_cost_history(levels: dict[str, pd.Series], window: int, tenor: float,
                        r: float) -> pd.DataFrame:
    """Month-end cost of a `tenor` ATM-forward call, % of notional, priced at trailing realised vol.

    At-the-money-forward, the premium / notional depends only on sigma * sqrt(T):
        e^{-rT} (2 N(sigma sqrt T / 2) - 1)
    so the series isolates the effect of each index's volatility.
    """
    out = {}
    for name, lv in levels.items():
        vol = realised_vol(lv, window).dropna()
        vol = vol.groupby(vol.index.to_period("M")).tail(1)     # last actual day of each month
        out[name] = pd.Series(np.exp(-r * tenor) * (2 * norm.cdf(vol.values * np.sqrt(tenor) / 2) - 1),
                              index=vol.index)
    return pd.DataFrame(out).dropna()


def pricing_snapshot(levels: dict[str, pd.Series], carries: dict[str, float], cfg: dict,
                     r: float) -> pd.DataFrame:
    """Price the configured structures on each index today, spot rebased to 100."""
    rows = []
    T = cfg["tenor_years"]
    ra = cfg["range_accrual"]
    for name, lv in levels.items():
        sigma = float(realised_vol(lv, cfg["vol_window"]).dropna().iloc[-1])
        b = carries[name]
        S = 100.0
        F = S * np.exp(b * T)
        k_dig = S * cfg["digital_strike"]
        ra_val, _ = range_accrual(S, S * ra["lower"], S * ra["upper"], ra["tenor_years"],
                                  r, b, sigma, ra["coupon"])
        rows.append({
            "underlying": name,
            "pricing_vol": sigma,
            "atmf_call": bsm(S, F, T, r, b, sigma, "call"),
            "atmf_put": bsm(S, F, T, r, b, sigma, "put"),
            "put_90": bsm(S, 0.9 * S, T, r, b, sigma, "put"),
            "digital_flat": digital_call(S, k_dig, T, r, b, sigma, 0.0, payout=100),
            "digital_skew": digital_call(S, k_dig, T, r, b, sigma, cfg["skew"], payout=100),
            "range_accrual": ra_val,
            "range_accrual_max": 100 * ra["coupon"] * ra["tenor_years"] * np.exp(-r * ra["tenor_years"]),
        })
    return pd.DataFrame(rows).set_index("underlying")


def greeks_through_expiry(sigma: float, r: float, b: float, days: int,
                          moneyness: list[float]) -> pd.DataFrame:
    """Greeks of a call (and a digital's delta) as expiry approaches, at fixed spot/strike ratios."""
    rows = []
    K = 100.0
    for m in moneyness:
        S = K * m
        for d in range(days, 0, -1):
            T = d / 365
            g = greeks(S, K, T, r, b, sigma, "call")
            h = S * 1e-4
            dig_delta = (digital_call(S + h, K, T, r, b, sigma, payout=100)
                         - digital_call(S - h, K, T, r, b, sigma, payout=100)) / (2 * h)
            rows.append({"moneyness": m, "days_to_expiry": d, **g, "digital_delta": dig_delta})
    return pd.DataFrame(rows)


def hedge_study(level: pd.Series, window: int, tenor_days: int, r: float = 0.0) -> pd.DataFrame:
    """Sell a `tenor_days` ATM call every month, priced at trailing realised vol,
    and delta-hedge it daily at that same vol. Record seller P&L as % of spot.

    Daily hedging P&L is approximately 0.5 * Gamma * S^2 * (sigma_priced^2 - sigma_realised^2) * dt,
    so the spread of outcomes measures how badly trailing vol forecasts the vol
    that actually occurs over the option's life.
    """
    lv = level.dropna()
    vol = realised_vol(lv, window)
    starts = lv.groupby([lv.index.year, lv.index.month]).head(1).index
    pos = {d: i for i, d in enumerate(lv.index)}
    rows = []
    for t0 in starts:
        i0 = pos[t0]
        if i0 < window or i0 + tenor_days >= len(lv) or np.isnan(vol.iloc[i0]):
            continue
        sigma = float(vol.iloc[i0])
        path = lv.iloc[i0:i0 + tenor_days + 1].values
        S0 = path[0]
        K = S0
        T0 = tenor_days / TRADING_DAYS
        premium = bsm(S0, K, T0, r, r, sigma, "call")
        hedge = 0.0
        for j in range(tenor_days):
            T = (tenor_days - j) / TRADING_DAYS
            delta = greeks(path[j], K, T, r, r, sigma, "call")["delta"]
            hedge += delta * (path[j + 1] - path[j])
        payoff = max(path[-1] - K, 0.0)
        realised = np.log(path[1:] / path[:-1]).std() * np.sqrt(TRADING_DAYS)
        rows.append({"start": t0, "pricing_vol": sigma, "realised_vol": realised,
                     "premium_pct": premium / S0, "pnl_pct": (premium - payoff + hedge) / S0})
    return pd.DataFrame(rows).set_index("start")


def hedge_summary(study: pd.DataFrame) -> dict:
    p = study["pnl_pct"]
    return {
        "months": int(len(p)),
        "avg_premium_pct": float(study["premium_pct"].mean()),
        "avg_pnl_pct": float(p.mean()),
        "pnl_std_pct": float(p.std()),
        "pnl_5th_pct": float(p.quantile(0.05)),
        "pct_months_losing": float((p < 0).mean()),
        "worst_pnl_vs_premium": float((p / study["premium_pct"]).min()),
        "vol_forecast_error": float((study["realised_vol"] - study["pricing_vol"]).abs().mean()),
    }
