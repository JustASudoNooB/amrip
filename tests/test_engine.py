"""Correctness tests for the index calculation. Run: python -m pytest -q"""
import copy
from pathlib import Path

import numpy as np
import pandas as pd
import pytest
import yaml

from indexing import oversight
from indexing.data import align_to_calendar, cash_rate_series, synthetic_prices
from indexing.engine import calculate_index, rebalance_schedule
from indexing.strategies import _cap_and_renormalise, momentum, risk_parity_vol_target

CFG = yaml.safe_load(open(Path(__file__).resolve().parent.parent / "indexing" / "indices.yaml", encoding="utf-8"))
ASSETS = ["NIFTY", "NDX", "GOLD", "GSEC"]


@pytest.fixture(scope="module")
def market():
    px = synthetic_prices(ASSETS, end="2020-12-31")
    return px, cash_rate_series(px.index, 0.065)


@pytest.mark.parametrize("code", ["MAVT", "XMOM"])
def test_daily_attribution_reconciles(market, code):
    px, cash = market
    res = calculate_index(code, CFG["indices"][code], px, cash)
    daily = res.levels["TR"].pct_change().fillna(0)
    assert np.allclose(daily, res.contributions.sum(axis=1), atol=1e-12)


@pytest.mark.parametrize("code", ["MAVT", "XMOM"])
def test_weights_sum_to_one(market, code):
    px, cash = market
    res = calculate_index(code, CFG["indices"][code], px, cash)
    assert np.allclose(res.weights.sum(axis=1), 1.0)


def test_no_lookahead(market):
    """Changing prices after a signal date must not change that rebalance's weights."""
    px, cash = market
    spec = CFG["indices"]["MAVT"]
    base = calculate_index("MAVT", spec, px, cash)
    sig = base.rebalances["signal_date"].iloc[10]
    shocked = px.copy()
    shocked.loc[shocked.index > sig] *= 3.0
    alt = calculate_index("MAVT", spec, shocked, cash)
    exe = base.rebalances.index[10]
    pd.testing.assert_series_equal(base.targets.loc[exe], alt.targets.loc[exe])


def test_execution_lag(market):
    px, _ = market
    sched = rebalance_schedule(px.index, "monthly", lag=1, warmup=64)
    pos = {d: i for i, d in enumerate(px.index)}
    assert all(pos[e] - pos[s] == 1 for s, e in sched)


def test_costs_and_fees_reduce_level(market):
    px, cash = market
    spec = copy.deepcopy(CFG["indices"]["XMOM"])
    with_cost = calculate_index("XMOM", spec, px, cash).levels["TR"].iloc[-1]
    spec["cost_bps"] = 0
    spec["fee_bps_pa"] = 0
    no_cost = calculate_index("XMOM", spec, px, cash).levels["TR"].iloc[-1]
    assert no_cost > with_cost


def test_er_equals_tr_when_cash_rate_zero(market):
    px, _ = market
    zero = cash_rate_series(px.index, 0.0)
    res = calculate_index("MAVT", CFG["indices"]["MAVT"], px, zero)
    assert np.allclose(res.levels["TR"], res.levels["ER"])


def test_vol_target_scaling():
    px = synthetic_prices(ASSETS, end="2014-12-31")
    w = risk_parity_vol_target(px, vol_lookback=63, target_vol=0.08, max_leverage=1.5, max_weight=0.6)
    rets = np.log(px).diff().iloc[-63:]
    ex_ante = np.sqrt(w @ (rets.cov() * 252) @ w)
    if w.sum() < 1.5 - 1e-9:                 # leverage cap not binding
        assert ex_ante == pytest.approx(0.08, rel=1e-9)
    else:
        assert ex_ante < 0.08


def test_leverage_cap_binds():
    px = synthetic_prices(ASSETS, end="2014-12-31")
    w = risk_parity_vol_target(px, 63, target_vol=2.0, max_leverage=1.5, max_weight=0.6)
    assert w.sum() == pytest.approx(1.5)


def test_cap_and_renormalise():
    w = _cap_and_renormalise(pd.Series([0.7, 0.2, 0.1], index=list("abc")), cap=0.5)
    assert w.max() <= 0.5 + 1e-12 and w.sum() == pytest.approx(1.0)


def test_momentum_absolute_filter():
    dates = pd.bdate_range("2020-01-01", periods=300)
    up = np.linspace(100, 150, 300)
    down = np.linspace(100, 70, 300)
    px = pd.DataFrame({"A": up, "B": down, "C": up * 0.5}, index=dates)
    w = momentum(px, lookback=252, skip=21, top_n=2, absolute_filter=True)
    assert w["B"] == 0 and w["A"] == 0.5 and w["C"] == 0.5


def test_oversight_flags_injected_errors(market):
    px, cash = market
    raw = px.copy()
    raw.loc[raw.index[500]:raw.index[505], "GOLD"] = raw["GOLD"].iloc[499]   # stale
    raw.iloc[800, raw.columns.get_loc("NDX")] *= 1.5                          # bad tick
    raw.iloc[900:910, raw.columns.get_loc("GSEC")] = np.nan                   # long gap
    raw["EMPTY"] = np.nan                                                     # dead ticker
    cal = raw.index
    aligned, filled = align_to_calendar(raw, cal, 3)
    res = calculate_index("MAVT", CFG["indices"]["MAVT"], aligned, cash)
    log = oversight.run_oversight(raw, aligned, filled, cal, [res], CFG)
    checks = set(log["check"])
    assert {"stale_price", "price_jump", "gap_beyond_ffill_limit", "missing_series",
            "forward_filled"} <= checks
    assert "attribution_break" not in checks
