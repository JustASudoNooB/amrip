"""Writes site/data.json: the cleaned prices the index engine uses, the cash rate, and the engine's answers.

    python run_index.py download      # once, needs the internet
    python site/make_data.py

The page runs a copy of the rulebook in the browser. `check` holds the Python results it must reproduce.
"""
import copy
import json
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent))

import numpy as np  # noqa: E402
import pandas as pd  # noqa: E402

import run_index  # noqa: E402
from indexing.analytics import performance_stats  # noqa: E402
from indexing.engine import calculate_index  # noqa: E402
from indexing.strategies import STRATEGIES  # noqa: E402

A = ["NIFTY", "NDX", "GOLD", "GSEC"]


def stats(level, cash):
    s = performance_stats(level, cash)
    return [round(float(v), 6) for v in (s["cagr"], s["vol"], s["sharpe"], s["max_drawdown"], level.iloc[-1])]


def scaled(raw, history, target, cap):
    """The rulebook's volatility target (section 4.1, steps 4 to 6) applied to any raw weights."""
    if target is None or raw.sum() == 0:
        return raw
    held = raw.index[raw != 0]
    r = np.log(history[held]).diff()
    vol = max(float(np.sqrt(raw[held] @ (r.iloc[-n:].cov() * 252) @ raw[held])) for n in (63, 21))
    return raw * min(target / vol, cap)


def hand(history, share, target=None, cap=1.0, vol_lookback=63, **_):
    """Fixed shares set by hand. With a target, shares are spread over the assets that have 63 clean returns."""
    raw = pd.Series(share, index=history.columns, dtype=float)
    raw[~np.log(history).diff().iloc[-vol_lookback:].notna().all()] = 0.0
    return raw if target is None else scaled(raw / raw.sum(), history, target, cap)


def loud_momentum(history, target, cap, **_):
    return scaled(STRATEGIES["momentum"](history, 252, 21, 2, True), history, target, cap)


def main():
    cfg = run_index.load_config()
    m = run_index.prepare(cfg, False)
    px, cash, spread = m["aligned"][A], m["cash"], run_index.spread(cfg)
    days = px.index
    out = {"start": str(days[0].date()), "day": (days - days[0]).days.tolist(),
           "px": [[None if np.isnan(v) else float(f"{v:.7g}") for v in px[a]] for a in A], "check": {}, "spread": spread,
           "cash": [[int((d - days[0]).days), round(float(v), 5)] for d, v in cash[cash.diff().ne(0)].items()]}
    for code in ("MAVT", "XMOM"):
        spec = cfg["indices"][code]
        r = calculate_index(code, spec, px, cash, spread)
        out["check"][code] = stats(r.levels["TR"], cash)
        bare = copy.deepcopy(spec)
        bare["assets"] = [a for a in A if a != "NDX"]
        out["check"][code + " without NDX"] = stats(calculate_index(code, bare, px[bare["assets"]], cash, spread).levels["TR"], cash)
        if code == "MAVT":
            e = r.weights[A].sum(axis=1)
            print("exposure early 2020", e.loc["2020-02-14":"2020-04-15"].iloc[::4].round(2).to_dict())
    # the desk can also do things the rulebook does not; the same engine checks those
    STRATEGIES["hand"], STRATEGIES["loud_momentum"] = hand, loud_momentum
    M, X = cfg["indices"]["MAVT"], cfg["indices"]["XMOM"]
    def variant(name, base, frame=px, control=True, since=None, **over):
        spec = copy.deepcopy(base)
        spec["params"].update(over.pop("params", {}))
        spec.update(over)
        if not control:
            spec.pop("vol_control", None)
        level = calculate_index(name, spec, frame, cash, spread).levels["TR"].loc[since:]
        out["check"][name] = stats(level / level.iloc[0] * 100, cash)
    variant("MAVT limiter off", M, control=False, params={"target_vol": 99.0, "max_leverage": 1.0})
    variant("MAVT at 12% and 200%", M, params={"target_vol": .12, "max_leverage": 2.0})
    even = [.25, .25, .25, .25]
    variant("hand, even, limited", M, strategy="hand", params={"share": even, "target": .08, "cap": 1.5})
    variant("hand, 60/20/10/30, open", M, control=False, strategy="hand", params={"share": [.6, .2, .1, .3]})
    variant("XMOM limited", X, strategy="loud_momentum", vol_control={"band": .1}, since="2013-02-04",
            params={"target": .08, "cap": 1.5, "target_vol": .08, "max_leverage": 1.5, "vol_lookback": 63, "short_vol_lookback": 21, "lookback": 252})
    # 19 December 2019: the vendor missed two ETF splits for two days
    dirty = px.copy()
    out["bad"] = []
    for a in ("NIFTY", "GOLD"):
        for d in ("2019-12-19", "2019-12-20"):
            dirty.loc[d, a] = m["raw"].loc[d, a]
            out["bad"].append([A.index(a), int(days.get_loc(pd.Timestamp(d))), float(f"{m['raw'].loc[d, a]:.7g}")])
    variant("MAVT, gate off", M, frame=dirty)
    n = px["NIFTY"].loc["2012-05-03":]
    out["check"]["NIFTY"] = stats(n / n.iloc[0] * 100, cash)
    log = pd.read_csv(HERE.parent / "outputs" / "index" / "oversight_log.csv") if (HERE.parent / "outputs" / "index" / "oversight_log.csv").exists() else None
    if log is not None:
        out["log"] = log.groupby(["check", "severity"]).size().reset_index(name="n").values.tolist()
    (HERE / "data.json").write_text(json.dumps(out), encoding="utf-8")
    for k, v in out["check"].items():
        print(k, v)
    print(len(days), days[0].date(), days[-1].date(), out["cash"][:3], out.get("log"))


if __name__ == "__main__":
    main()
