"""Build data_store/index/nse_holidays.csv and nse_special_sessions.csv.

Base list: XNSE calendar from pandas_market_calendars / exchange_calendars.
Overrides: dates where the base list disagrees with NSE holiday circulars.
Checked against the published 2025 and 2026 lists; add rows to OVERRIDES when
a new circular is issued (and re-run).
"""
from pathlib import Path

import pandas as pd
import pandas_market_calendars as mcal

OUT = Path(__file__).resolve().parent.parent / "data_store" / "index"

# date, action, note
OVERRIDES = [
    ("2025-10-21", "add", "Diwali Laxmi Pujan (muhurat session only); missing from base calendar"),
    ("2012-10-26", "add", "Bakri Id; missing from base calendar"),
]

# Saturday sessions on Union Budget days and NSE special live sessions (disaster-recovery
# site tests). Exchange open on a non-business day; excluded from the index calendar.
OTHER_SPECIAL = {"2015-02-28": "budget_session", "2020-02-01": "budget_session",
                 "2025-02-01": "budget_session", "2024-01-20": "special_live_session",
                 "2024-03-02": "special_live_session", "2024-05-18": "special_live_session"}

# Diwali muhurat sessions: one-hour symbolic trading on an exchange holiday or weekend.
# Vendors often deliver a daily bar for these dates; the index treats them as non-business days.
MUHURAT = ["2012-11-13", "2013-11-03", "2014-10-23", "2015-11-11", "2016-10-30",
           "2017-10-19", "2018-11-07", "2019-10-27", "2020-11-14", "2021-11-04",
           "2022-10-24", "2023-11-12", "2024-11-01", "2025-10-21", "2026-11-08"]


def main(start="2012-01-01", end="2026-12-31"):
    cal = mcal.get_calendar("XNSE")
    h = pd.DatetimeIndex(cal.holidays().holidays)
    h = h[(h >= start) & (h <= end) & (h.dayofweek < 5)]
    df = pd.DataFrame({"date": h, "source": "XNSE base calendar"})
    for date, action, note in OVERRIDES:
        d = pd.Timestamp(date)
        if action == "add" and d not in set(df["date"]):
            df.loc[len(df)] = [d, f"override: {note}"]
        elif action == "remove":
            df = df[df["date"] != d]
    # The base calendar models weekday muhurat days as (short) trading sessions.
    # NSE lists them as holidays (Diwali Laxmi Pujan), so they are added here.
    for d in pd.to_datetime(MUHURAT):
        if d.dayofweek < 5 and d not in set(df["date"]) and start <= str(d.date()) <= end:
            df.loc[len(df)] = [d, "muhurat day: listed NSE holiday, symbolic session only"]
    df = df.sort_values("date")
    OUT.mkdir(exist_ok=True)
    df.to_csv(OUT / "nse_holidays.csv", index=False, date_format="%Y-%m-%d")
    sessions = pd.concat([
        pd.DataFrame({"date": pd.to_datetime(MUHURAT), "session": "diwali_muhurat"}),
        pd.DataFrame({"date": pd.to_datetime(list(OTHER_SPECIAL)), "session": list(OTHER_SPECIAL.values())}),
    ]).sort_values("date")
    sessions.to_csv(
        OUT / "nse_special_sessions.csv", index=False, date_format="%Y-%m-%d")
    print(f"{len(df)} weekday holidays written; {len(sessions)} special sessions")
    print(df.groupby(df["date"].dt.year).size().to_string())


if __name__ == "__main__":
    main()
