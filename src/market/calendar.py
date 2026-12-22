"""Taiwan stock-market trading calendar (from FinMind `TaiwanStockTradingDate`).

Used to decide whether the next trading day is the last one of its month, so the
month-end deployment of strategy Main is correct around holidays (e.g. Lunar New Year).
The calendar is cached in data/_shared/trading_calendar.csv; if FinMind is unreachable the
cached copy is used, and if there is none the weekday (Mon-Fri) calendar is the fallback.
"""
from __future__ import annotations

from typing import Optional

import pandas as pd

from ..config import DATA_DIR
from .finmind import request_finmind

CALENDAR_CSV = DATA_DIR / "_shared" / "trading_calendar.csv"


def refresh_calendar(token: Optional[str] = None) -> Optional[pd.DatetimeIndex]:
    """Fetch trading dates from the start of last year to the end of next year and cache
    them. Returns the calendar, or None if the fetch failed (cached copy stays)."""
    today = pd.Timestamp.today()
    start = f"{today.year - 1}-01-01"
    end = f"{today.year + 1}-12-31"
    try:
        rows = request_finmind("TaiwanStockTradingDate", "", start, end, token)
        dates = pd.to_datetime(pd.DataFrame(rows)["date"])
    except Exception as e:
        print(f"  交易日曆抓取失敗，改用快取／週一至週五推估：{e}")
        return None
    if len(dates) < 200:
        print("  交易日曆筆數異常，忽略")
        return None
    cal = pd.DatetimeIndex(sorted(set(dates)))
    CALENDAR_CSV.parent.mkdir(parents=True, exist_ok=True)
    pd.DataFrame({"date": cal.strftime("%Y-%m-%d")}).to_csv(CALENDAR_CSV, index=False)
    return cal


def load_calendar() -> Optional[pd.DatetimeIndex]:
    if not CALENDAR_CSV.exists():
        return None
    df = pd.read_csv(CALENDAR_CSV, parse_dates=["date"])
    return pd.DatetimeIndex(sorted(df["date"])) if len(df) else None


def next_two_trading_days(after: pd.Timestamp,
                          calendar: Optional[pd.DatetimeIndex]) -> tuple[pd.Timestamp, pd.Timestamp]:
    """The first two trading days strictly after `after` (calendar if it covers them,
    otherwise weekdays)."""
    if calendar is not None and len(calendar) and calendar[-1] > after + pd.Timedelta(days=10):
        future = calendar[calendar > after]
        if len(future) >= 2:
            return future[0], future[1]
    n1 = after + pd.offsets.BDay(1)
    return n1, n1 + pd.offsets.BDay(1)


def is_next_trading_day_month_end(last_date: pd.Timestamp,
                                  calendar: Optional[pd.DatetimeIndex] = None) -> bool:
    """Whether the trading day after `last_date` is the last one of its month."""
    nxt, after = next_two_trading_days(last_date, calendar)
    return after.month != nxt.month
