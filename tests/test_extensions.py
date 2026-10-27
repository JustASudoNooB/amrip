"""Tests for the shadow calculation, calendar, amendment tool and option pricing."""
from pathlib import Path

import numpy as np
import pandas as pd
import pytest
import yaml

from indexing import amend, oversight, shadow
from indexing import options as opt
from indexing.data import align_to_calendar, build_calendar, cash_rate_series, synthetic_prices
from indexing.engine import calculate_index

CFG = yaml.safe_load(open(Path(__file__).resolve().parent.parent / "indexing" / "indices.yaml", encoding="utf-8"))
ASSETS = ["NIFTY", "NDX", "GOLD", "GSEC"]


@pytest.fixture(scope="module")
def market():
    px = synthetic_prices(ASSETS, end="2019-12-31")
    return px, cash_rate_series(px.index, 0.065)


# ---------------------------------------------------------------- shadow
@pytest.mark.parametrize("code", ["MAVT", "XMOM"])
def test_shadow_matches_engine(market, code):
    px, cash = market
    res = calculate_index(code, CFG["indices"][code], px, cash)
    sh = shadow.shadow_levels(px, cash, res.targets, res.spec)
    cmp = shadow.compare(res.levels, sh)
    assert not cmp["break"].any()


def test_shadow_catches_edited_weight(market):
    px, cash = market
    res = calculate_index("MAVT", CFG["indices"]["MAVT"], px, cash)
    tampered = res.targets.copy()
    bad_date = tampered.index[20]
    tampered.loc[bad_date, "GOLD"] += 0.02
    cmp = shadow.compare(res.levels, shadow.shadow_levels(px, cash, tampered, res.spec))
    assert cmp["break"].any()
    assert cmp.index[cmp["break"]][0] >= bad_date       # no break before the edited rebalance


# ---------------------------------------------------------------- calendar
def test_holidays_and_muhurat(market):
    px, _ = market
    holiday, muhurat, rogue = pd.Timestamp("2018-03-02"), pd.Timestamp("2018-11-07"), pd.Timestamp("2018-08-22")
    raw = px.drop([holiday])                        # vendor correctly skips a holiday
    holidays = pd.DatetimeIndex([holiday, muhurat, rogue])
    cal = build_calendar(raw, "NIFTY", holidays)
    assert muhurat not in cal and rogue not in cal
    rows = oversight.check_calendar(raw, "NIFTY", holidays, pd.DatetimeIndex([muhurat]))
    by_date = {pd.Timestamp(r["date"]): (r["check"], r["severity"]) for r in rows if r["date"]}
    assert by_date[muhurat] == ("special_session_print", "INFO")
    assert by_date[rogue] == ("print_on_exchange_holiday", "WARN")


# ---------------------------------------------------------------- amend
def test_amend_changes_only_requested_parameter():
    spec = CFG["indices"]["MAVT"]
    new, changes = amend.apply_changes(spec, ["cost_bps.NDX=30", "params.target_vol=0.1"], None, None)
    assert new["cost_bps"]["NDX"] == 30 and new["params"]["target_vol"] == 0.1
    assert spec["cost_bps"]["NDX"] == 20                # original untouched
    assert [c["parameter"] for c in changes] == ["cost_bps.NDX", "params.target_vol"]
    with pytest.raises(KeyError):
        amend.apply_changes(spec, ["params.not_a_param=1"], None, None)


def test_amend_higher_cost_lowers_return(market):
    px, cash = market
    spec = CFG["indices"]["MAVT"]
    new, _ = amend.apply_changes(spec, ["cost_bps.NIFTY=40", "cost_bps.GSEC=60"], None, None)
    res = amend.impact("MAVT", spec, new, px, cash)
    assert res["table"].loc["CAGR", "Change"] < 0
    assert res["table"].loc["Cost drag p.a.", "Change"] > 0


# ---------------------------------------------------------------- options
S, K, T, R, B, SIG = 100.0, 105.0, 0.75, 0.065, 0.06, 0.2


def test_put_call_parity():
    c = opt.bsm(S, K, T, R, B, SIG, "call")
    p = opt.bsm(S, K, T, R, B, SIG, "put")
    assert c - p == pytest.approx(S * np.exp((B - R) * T) - K * np.exp(-R * T), abs=1e-12)


def test_greeks_match_finite_differences():
    g = opt.greeks(S, K, T, R, B, SIG)
    h = 1e-3
    up, mid, dn = (opt.bsm(S + h, K, T, R, B, SIG), opt.bsm(S, K, T, R, B, SIG),
                   opt.bsm(S - h, K, T, R, B, SIG))
    assert g["delta"] == pytest.approx((up - dn) / (2 * h), rel=1e-6)
    assert g["gamma"] == pytest.approx((up - 2 * mid + dn) / h**2, rel=1e-4)
    vega_fd = (opt.bsm(S, K, T, R, B, SIG + 1e-4) - opt.bsm(S, K, T, R, B, SIG - 1e-4)) / 2e-4 / 100
    assert g["vega"] == pytest.approx(vega_fd, rel=1e-6)


def test_digital_with_skew_equals_call_spread():
    skew = -0.15
    F = S * np.exp(B * T)

    def call(k):
        return opt.bsm(S, k, T, R, B, SIG + skew * np.log(k / F))

    h = 1e-3
    spread = (call(K - h) - call(K + h)) / (2 * h)
    assert opt.digital_call(S, K, T, R, B, SIG, skew) == pytest.approx(spread, rel=1e-6)
    assert opt.digital_call(S, K, T, R, B, SIG, skew) > opt.digital_call(S, K, T, R, B, SIG, 0.0)


def test_range_accrual_closed_form_vs_monte_carlo():
    closed, _ = opt.range_accrual(S, 95, 110, 1.0, R, B, 0.15, 0.08)
    mc, se = opt.range_accrual_mc(S, 95, 110, 1.0, R, B, 0.15, 0.08)
    assert abs(closed - mc) < 3 * se


def test_hedge_study_runs(market):
    px, _ = market
    study = opt.hedge_study(px["NIFTY"], 63, 21)
    assert len(study) > 50 and study["premium_pct"].gt(0).all()


# ---------------------------------------------------------------- data repairs
def test_repair_spikes_removes_scale_error_only():
    from indexing.clean import repair_spikes
    dates = pd.bdate_range("2020-01-01", periods=30)
    s = pd.Series(np.linspace(100, 110, 30), index=dates)
    s.iloc[10:12] /= 100                     # missing 1:100 split adjustment for two prints
    s.iloc[20:] *= 0.80                      # a genuine 20% fall that does not revert
    clean, log = repair_spikes(s.to_frame("GOLD"), threshold=0.15, max_days=5, tol=0.05)
    assert clean["GOLD"].iloc[10:12].isna().all()
    assert clean["GOLD"].iloc[20:].notna().all()
    assert len(log) == 1 and "x100" in log[0]["detail"]


def test_shadow_matches_engine_with_late_constituent(market):
    px, cash = market
    late = px.copy()
    late.loc[late.index < "2016-01-01", "GSEC"] = np.nan   # constituent with no early history
    res = calculate_index("MAVT", CFG["indices"]["MAVT"], late, cash)
    cmp = shadow.compare(res.levels, shadow.shadow_levels(late, cash, res.targets, res.spec))
    assert not cmp["break"].any() and cmp["TR_shadow"].notna().all()



# ---------------------------------------------------------------- vol control, funding
def test_daily_vol_control_trades_and_reconciles(market):
    px, cash = market
    res = calculate_index("MAVT", CFG["indices"]["MAVT"], px, cash, borrow_spread=0.015)
    kinds = res.rebalances["kind"].value_counts()
    assert kinds.get("vol_control", 0) > 0 and kinds.get("monthly", 0) > 0
    daily = res.levels["TR"].pct_change().fillna(0)
    assert np.allclose(daily, res.contributions.sum(axis=1), atol=1e-12)
    assert (res.targets.sum(axis=1) <= CFG["indices"]["MAVT"]["params"]["max_leverage"] + 1e-9).all()


def test_borrow_spread_costs_only_when_levered(market):
    px, cash = market
    spec = CFG["indices"]["MAVT"]
    base = calculate_index("MAVT", spec, px, cash, 0.0).levels["TR"].iloc[-1]
    paid = calculate_index("MAVT", spec, px, cash, 0.02).levels["TR"].iloc[-1]
    assert paid < base
    unlev = dict(spec, params=dict(spec["params"], max_leverage=1.0))
    a = calculate_index("MAVT", unlev, px, cash, 0.0).levels["TR"]
    b = calculate_index("MAVT", unlev, px, cash, 0.02).levels["TR"]
    assert np.allclose(a, b)


def test_shadow_matches_with_vol_control_and_spread(market):
    px, cash = market
    spec = CFG["indices"]["MAVT"]
    res = calculate_index("MAVT", spec, px, cash, 0.015)
    cmp = shadow.compare(res.levels, shadow.shadow_levels(px, cash, res.targets, spec, 0.015))
    assert not cmp["break"].any()


def test_fx_conversion_uses_prior_close():
    from indexing.data import construct_inputs
    d = pd.to_datetime(["2024-01-01", "2024-01-02", "2024-01-03"])
    raw = pd.DataFrame({"NIFTY": [1.0, 1.0, 1.0], "NDX": [100.0, 110.0, 120.0],
                        "USDINR": [80.0, 81.0, 82.0]}, index=d)
    uni = {"NIFTY": {}, "NDX": {"fx": "USDINR", "lag_days": 1}}
    out = construct_inputs(raw, uni, "NIFTY")
    assert np.isnan(out.loc["2024-01-01", "NDX"])
    assert out.loc["2024-01-02", "NDX"] == 100.0 * 80.0       # Jan-1 US close x Jan-1 FX
    assert out.loc["2024-01-03", "NDX"] == 110.0 * 81.0
