"""Price repairs applied before index calculation. Every repair is logged.

Spike-and-revert: a constituent jumps by more than `threshold` and returns to
within `tol` of its pre-jump level within `max_days`. A real move does not
revert exactly; a vendor error does. The usual cause in Yahoo's NSE ETF data
is a unit split (1:10, 1:100) whose adjustment is missing for a day or two
around the ex-date, so the bad prints sit at 1/10 or 1/100 of the true level.
The bad prints are removed and the previous close is carried, as for any
missing print (rulebook section 7).

Eligibility: a constituent can be given an `eligible_from` date in the config
when its early price history is unreliable (e.g. an illiquid ETF in its first
years). Before that date it is treated as having no price.
"""
from __future__ import annotations

import numpy as np
import pandas as pd


def repair_spikes(prices: pd.DataFrame, threshold: float = 0.15, max_days: int = 5,
                  tol: float = 0.05) -> tuple[pd.DataFrame, list[dict]]:
    clean = prices.copy()
    log = []
    for col in clean.columns:
        s = clean[col].dropna()
        vals = s.values.copy()
        i = 1
        while i < len(vals):
            base = vals[i - 1]
            r = vals[i] / base - 1
            if abs(r) > threshold:
                for k in range(i + 1, min(i + 1 + max_days, len(vals))):
                    if abs(vals[k] / base - 1) < tol:
                        bad = s.index[i:k]
                        factor = base / vals[i]
                        clean.loc[bad, col] = np.nan
                        scale = (f"scale error x{factor:.0f}" if factor > 5
                                 else f"scale error x1/{1 / factor:.0f}" if factor < 0.2
                                 else f"{r:+.1%} print")
                        log.append({
                            "date": bad[0].date(), "scope": col, "check": "spike_repaired",
                            "severity": "INFO",
                            "detail": (f"{len(bad)} print(s) {bad[0].date()} to {bad[-1].date()} removed "
                                       f"({scale}, reverted within {k - i} day(s)); previous close carried"),
                        })
                        i = k
                        break
            i += 1
    return clean, log


def apply_eligibility(prices: pd.DataFrame, universe: dict) -> tuple[pd.DataFrame, list[dict]]:
    out = prices.copy()
    log = []
    for key, spec in universe.items():
        start = spec.get("eligible_from")
        if start and key in out.columns:
            n = int(out.loc[out.index < pd.Timestamp(start), key].notna().sum())
            out.loc[out.index < pd.Timestamp(start), key] = np.nan
            log.append({"date": pd.Timestamp(start).date(), "scope": key, "check": "eligibility_start",
                        "severity": "INFO",
                        "detail": f"{n} earlier prints excluded: {spec.get('eligibility_note', 'see rulebook section 3')}"})
    return out, log
