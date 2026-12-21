"""Strategy VII: strategy VI's entry/add rules + month-end deployment + trailing-stop
exit, backtested with NEXT-DAY execution (no look-ahead).

Why: the user can only act the trading day *after* the daily update (which runs after
the close), so every signal decided on day t's close is executed on day t+1. Only
daily closes are available, so day t+1's close is used as the fill price.

Rules (decided on each day's close, executed the next trading day):
  1. Entry      : CASH & close < MA5 & pool > 0           → BUY_TRANCHE_1 (pool × 0.5)
  2. Add        : holding & not trailing & close < MA20    → BUY_TRANCHE_2 (whole pool)
  3. Month-end  : holding & not trailing & pool > 0, and the next trading day is the
                  last trading day of the month              → BUY_TRANCHE_2 (whole pool)
                  (calendar rule: new monthly money never sits idle while holding)
  4. Trailing   : once close / avg_cost - 1 ≥ TRAIL_ACTIVATE (+7.5%) trailing mode starts;
                  the highest close since then is tracked, and when close falls more
                  than TRAIL_DROP (5%) below that peak → SELL_ALL. No adds while trailing.
  No stop-loss: a losing position is held and averaged down by later deposits.

Funding model is identical to strategies I / VI: 20K deposited into the capital pool on
the first trading day of every month.
"""
from __future__ import annotations

from dataclasses import dataclass
from typing import Optional

import numpy as np
import pandas as pd

from .backtest import BacktestResult, Deposit, Round, Trade, compute_stats
from .calendar_tw import next_two_trading_days
from .strategy import (
    Action,
    MONTHLY_DEPOSIT,
    Position,
    add_moving_averages,
    price_reachable_next_session,
)

TRAIL_ACTIVATE = 0.075   # 累積損益達 +7.5% 啟動移動停利
TRAIL_DROP = 0.05        # 自啟動後最高收盤回落 5% → 隔日全數出場
ENTRY_FRACTION = 0.5     # 空手進場投入資本池比例

BUY_FEE_RATE = 0.001425              # 手續費（未折扣）
SELL_FEE_RATE = 0.001425 + 0.001     # 手續費 + ETF 證交稅 0.1%


@dataclass
class PendingOrder:
    action: Action
    reason: str          # "MA5" | "MA20" | "MONTH_END" | "TRAIL"
    signal_date: pd.Timestamp


@dataclass
class BacktestResultVII(BacktestResult):
    pending: Optional[PendingOrder] = None       # 今日收盤後產生、明日要執行的委託
    trailing_active: bool = False
    trail_peak: float = 0.0
    signals: Optional[list] = None               # 每筆成交對應的訊號日 (list[PendingOrder])


def _is_last_trading_day_flags(dates: pd.Series, calendar: Optional[pd.DatetimeIndex] = None) -> np.ndarray:
    """flag[i] = True if dates[i] is the last trading day of its month. For the final
    row the month end is not yet observable, so use the trading calendar (or, without
    one, the weekday calendar)."""
    ym = (dates.dt.year * 100 + dates.dt.month).to_numpy()
    flags = np.zeros(len(ym), dtype=bool)
    if len(ym) == 0:
        return flags
    flags[:-1] = ym[1:] != ym[:-1]
    last = dates.iloc[-1]
    nxt, _ = next_two_trading_days(last, calendar)
    flags[-1] = nxt.month != last.month
    return flags


def next_trading_day_is_month_end(last_date: pd.Timestamp,
                                  calendar: Optional[pd.DatetimeIndex] = None) -> bool:
    """Whether the next trading day is the last one of its month. Uses the Taiwan
    trading calendar when given; otherwise a Mon-Fri estimate (holidays not modelled)."""
    nxt, after = next_two_trading_days(last_date, calendar)
    return after.month != nxt.month


def run_backtest_vii(
    df: pd.DataFrame,
    start_date: Optional[pd.Timestamp] = None,
    initial_capital: float = 0.0,
    monthly_deposit: float = MONTHLY_DEPOSIT,
    trail_activate: float = TRAIL_ACTIVATE,
    trail_drop: float = TRAIL_DROP,
    month_end_deploy: bool = True,
    with_fees: bool = False,
    lag: int = 1,
    calendar: Optional[pd.DatetimeIndex] = None,
) -> BacktestResultVII:
    """Strategy VII backtest. `lag=1` (default) = signal on today's close, fill at the
    next trading day's close. `lag=0` is only for research comparisons (look-ahead)."""
    df = add_moving_averages(df).reset_index(drop=True)
    if start_date is not None:
        work = df[df["date"] >= pd.Timestamp(start_date)].reset_index(drop=True)
    else:
        work = df

    dates = work["date"]
    closes = work["close"].to_numpy(dtype=float)
    ma5 = work["ma5"].to_numpy(dtype=float)
    ma20 = work["ma20"].to_numpy(dtype=float)
    ma60 = work["ma60"].to_numpy(dtype=float)
    month_end = _is_last_trading_day_flags(dates, calendar)
    buy_mult = 1 - BUY_FEE_RATE if with_fees else 1.0
    sell_mult = 1 - SELL_FEE_RATE if with_fees else 1.0

    capital_pool = initial_capital
    shares = 0.0
    avg_cost = 0.0
    position = Position.CASH
    trailing = False
    peak = 0.0
    pending: Optional[PendingOrder] = None
    last_deposit_month: Optional[tuple[int, int]] = None

    round_entry_date: Optional[pd.Timestamp] = None
    round_initial_capital = 0.0
    round_total_invested = 0.0
    round_position_max = Position.CASH

    trades: list[Trade] = []
    signals: list[PendingOrder] = []
    rounds: list[Round] = []
    deposits: list[Deposit] = []

    def execute(order: PendingOrder, date: pd.Timestamp, price: float) -> None:
        nonlocal capital_pool, shares, avg_cost, position, trailing, peak
        nonlocal round_entry_date, round_initial_capital, round_total_invested, round_position_max
        capital_before, shares_before, avg_before = capital_pool, shares, avg_cost
        action = order.action

        if action is Action.SELL_ALL:
            if shares <= 0:
                return
            proceeds = shares * price * sell_mult
            capital_pool += proceeds
            pnl = proceeds - round_total_invested
            rounds.append(Round(
                entry_date=round_entry_date,
                exit_date=date,
                days_held=(date - round_entry_date).days if round_entry_date is not None else 0,
                initial_capital=round_initial_capital,
                total_invested=round_total_invested,
                total_proceeds=proceeds,
                entry_avg_price=avg_cost,
                exit_price=price,
                position_taken=round_position_max,
                pnl=pnl,
                pnl_pct=pnl / round_total_invested if round_total_invested else 0.0,
                ma60_alerted=False,
                capital_after=capital_pool,
            ))
            invested = -proceeds
            shares = avg_cost = 0.0
            position = Position.CASH
            trailing, peak = False, 0.0
            round_entry_date = None
            round_initial_capital = round_total_invested = 0.0
            round_position_max = Position.CASH
        else:
            if capital_pool <= 1e-9:
                return
            if action is Action.BUY_TRANCHE_1:
                if shares > 0:     # already holding (should not happen) → treat as add
                    action = Action.BUY_TRANCHE_2
                else:
                    invest = capital_pool * ENTRY_FRACTION
                    round_entry_date = date
                    round_initial_capital = capital_pool
                    round_total_invested = 0.0
                    round_position_max = Position.HALF
                    position = Position.HALF
            if action is Action.BUY_TRANCHE_2:
                if shares <= 0:    # position closed before the add filled → skip
                    return
                invest = capital_pool
                position = Position.FULL
                round_position_max = Position.FULL
            new_shares = invest * buy_mult / price
            avg_cost = (avg_cost * shares + invest) / (shares + new_shares)
            shares += new_shares
            capital_pool -= invest
            round_total_invested += invest
            invested = invest

        trades.append(Trade(
            date=date, action=action, price=price,
            capital_before=capital_before, capital_after=capital_pool,
            shares_before=shares_before, shares_after=shares,
            avg_cost_before=avg_before, avg_cost_after=avg_cost,
            invested_amount=invested,
        ))
        signals.append(order)

    for i in range(len(closes)):
        date = dates.iloc[i]
        close = closes[i]

        ym = (date.year, date.month)
        if ym != last_deposit_month:
            if monthly_deposit > 0:
                capital_pool += monthly_deposit
                deposits.append(Deposit(date=date, year=date.year, month=date.month,
                                        amount=monthly_deposit, capital_after=capital_pool))
            last_deposit_month = ym

        # 1) 執行昨日收盤後產生的委託（lag=1），以今日收盤價成交
        if lag == 1 and pending is not None:
            execute(pending, date, close)
            pending = None

        if np.isnan(ma5[i]) or np.isnan(ma20[i]) or np.isnan(ma60[i]):
            continue

        # 2) 依今日收盤更新移動停利狀態
        order: Optional[PendingOrder] = None
        if shares > 0:
            if close / avg_cost - 1 >= trail_activate:
                trailing = True
            if trailing:
                peak = max(peak, close)
                if close < peak * (1 - trail_drop):
                    order = PendingOrder(Action.SELL_ALL, "TRAIL", date)

        # 3) 買進訊號（出場優先）
        if order is None and capital_pool > 1e-9:
            if shares <= 0:
                if close < ma5[i]:
                    order = PendingOrder(Action.BUY_TRANCHE_1, "MA5", date)
            elif not trailing:
                if close < ma20[i]:
                    order = PendingOrder(Action.BUY_TRANCHE_2, "MA20", date)
                elif (month_end_deploy and i + 1 < len(closes) and month_end[i + 1]):
                    order = PendingOrder(Action.BUY_TRANCHE_2, "MONTH_END", date)

        if order is not None:
            if lag == 1:
                pending = order
            else:
                execute(order, date, close)
                if order.action is Action.BUY_TRANCHE_1 and close < ma20[i] and capital_pool > 1e-9:
                    execute(PendingOrder(Action.BUY_TRANCHE_2, "MA20", date), date, close)

    # 資料最後一天：月底投入規則要用行事曆推估「下一交易日是否為月底」
    if (lag == 1 and pending is None and month_end_deploy and len(closes)
            and shares > 0 and not trailing and capital_pool > 1e-9
            and next_trading_day_is_month_end(dates.iloc[-1], calendar)):
        pending = PendingOrder(Action.BUY_TRANCHE_2, "MONTH_END", dates.iloc[-1])

    return BacktestResultVII(
        df=work if start_date is not None else df,
        trades=trades,
        rounds=rounds,
        deposits=deposits,
        stats=compute_stats(rounds),
        final_position=position,
        final_shares=shares,
        final_avg_cost=avg_cost,
        final_capital_pool=capital_pool,
        final_ma60_alerted_this_round=False,
        round_entry_date=round_entry_date,
        round_initial_capital=round_initial_capital,
        round_total_invested=round_total_invested,
        round_position_max=round_position_max,
        pending=pending,
        trailing_active=trailing,
        trail_peak=peak,
        signals=signals,
    )


ACTION_ZH_VII = {
    Action.BUY_TRANCHE_1: "第一批買進",
    Action.BUY_TRANCHE_2: "加碼買進",
    Action.SELL_ALL: "移動停利出場",
}

REASON_ZH_VII = {
    "MA5": "收盤跌破週線 MA5 · 投入資本池 × 0.5",
    "MA20": "收盤跌破月線 MA20 · 投入資本池全部",
    "MONTH_END": "月底資金不閒置 · 投入資本池全部",
    "TRAIL": f"自高點回落超過 {TRAIL_DROP * 100:.0f}% · 全數賣出",
}


def describe_pending_order(result: BacktestResultVII) -> Optional[dict]:
    """The order the user should place on the next trading day, if any."""
    p = result.pending
    if p is None:
        return None
    if p.action is Action.SELL_ALL:
        amount = None
    elif p.action is Action.BUY_TRANCHE_1:
        amount = result.final_capital_pool * ENTRY_FRACTION
    else:
        amount = result.final_capital_pool
    return {
        "action": p.action.value,
        "action_zh": ACTION_ZH_VII[p.action],
        "reason": p.reason,
        "reason_zh": REASON_ZH_VII[p.reason],
        "signal_date": p.signal_date.strftime("%Y-%m-%d"),
        "amount": round(amount, 2) if amount is not None else None,
        "shares": round(result.final_shares, 4) if p.action is Action.SELL_ALL else None,
        "note": "訊號依今日收盤判定，請於下一個交易日下單" + (
            "（若下個月第一個交易日才成交，該月新入金也會一併投入）" if p.action is not Action.SELL_ALL else ""),
    }


def describe_next_actions_vii(result: BacktestResultVII) -> list[dict]:
    """Price levels that would create an order at a future close (display only)."""
    hints: list[dict] = []
    last = result.df.iloc[-1]
    close = float(last["close"])
    ma5, ma20 = float(last["ma5"]), float(last["ma20"])
    avg = result.final_avg_cost
    pool = result.final_capital_pool

    if result.final_shares > 0:
        if result.trailing_active:
            stop = result.trail_peak * (1 - TRAIL_DROP)
            hints.append({
                "action": Action.SELL_ALL.value,
                "action_zh": "移動停利出場",
                "condition_zh": f"收盤低於 最高收盤 {result.trail_peak:.2f} × {1 - TRAIL_DROP:.2f}",
                "trigger_price": round(stop, 4),
                "price_note": "創新高後此出場價會跟著上移；觸發後於下一交易日賣出",
            })
        else:
            act = avg * (1 + TRAIL_ACTIVATE)
            if price_reachable_next_session(close, act):
                hints.append({
                    "action": "TRAIL_ACTIVATE",
                    "action_zh": "啟動移動停利",
                    "condition_zh": f"累積損益達 +{TRAIL_ACTIVATE * 100:.1f}%（不立即賣出）",
                    "trigger_price": round(act, 4),
                    "price_note": f"啟動後改追蹤最高收盤，回落 {TRAIL_DROP * 100:.0f}% 才出場",
                })
            if pool > 0 and price_reachable_next_session(close, ma20):
                hints.append({
                    "action": Action.BUY_TRANCHE_2.value,
                    "action_zh": "加碼買進",
                    "condition_zh": "收盤跌破月線 MA20",
                    "trigger_price": round(ma20, 4),
                    "amount": round(pool, 2),
                    "price_note": "以今日 MA20 估算；觸發後於下一交易日買進",
                })
    elif pool > 0 and price_reachable_next_session(close, ma5):
        hints.append({
            "action": Action.BUY_TRANCHE_1.value,
            "action_zh": "第一批買進",
            "condition_zh": "收盤跌破週線 MA5",
            "trigger_price": round(ma5, 4),
            "amount": round(pool * ENTRY_FRACTION, 2),
            "price_note": "以今日 MA5 估算；觸發後於下一交易日買進",
        })
    return hints
