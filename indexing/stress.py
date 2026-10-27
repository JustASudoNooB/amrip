"""Historical and hypothetical stress tests on index compositions."""
from __future__ import annotations

import pandas as pd


def historical_stress(levels: dict[str, pd.Series], prices: pd.DataFrame,
                      windows: dict) -> pd.DataFrame:
    """Return and max drawdown of each index and constituent over named windows."""
    rows = []
    series = dict(levels)
    series.update({c: prices[c] for c in prices.columns})
    for name, w in windows.items():
        start, end = pd.Timestamp(w["start"]), pd.Timestamp(w["end"])
        row = {"scenario": name, "window": f"{w['start']} to {w['end']}"}
        for key, s in series.items():
            seg = s.loc[start:end].dropna()
            if len(seg) < 2 or seg.index[0] > start + pd.Timedelta(days=7):
                row[key] = None                       # series not live at window start
                continue
            row[key] = seg.iloc[-1] / seg.iloc[0] - 1
        rows.append(row)
    return pd.DataFrame(rows).set_index("scenario")


def hypothetical_stress(weights: pd.Series, shocks: dict) -> pd.DataFrame:
    """Instantaneous P&L of the current composition under factor shocks.

    P&L = sum_i w_i * shock_i. Cash is assumed unshocked. Weights are the
    latest end-of-day composition, so leverage (sum of weights > 1) amplifies
    the shock exactly as it would in the live index.
    """
    rows = []
    assets = [c for c in weights.index if c != "CASH"]
    for name, shock in shocks.items():
        contrib = {a: weights[a] * shock.get(a, 0.0) for a in assets}
        rows.append({"scenario": name, **{f"{a}": v for a, v in contrib.items()},
                     "index_pnl": sum(contrib.values())})
    return pd.DataFrame(rows).set_index("scenario")
