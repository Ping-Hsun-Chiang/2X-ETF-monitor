"""Strategy Main: MA entry/add + month-end deployment + trailing-stop exit.

The user can only act the trading day after the daily update (which runs after the
close), so every signal decided on day t's close fills at day t+1's close.

Rules:
  1. Entry     : no holding & close < MA5                 → half of the pool
  2. Add       : holding, not trailing & close < MA20     → whole pool
  3. Month-end : holding, not trailing & the next trading day is the month's last
                 → whole pool (new monthly money never sits idle while holding)
  4. Trailing  : once profit reaches +7.5% the highest close is tracked; a close more
                 than 5% below that peak → sell everything. No adds while trailing.
No stop-loss: a losing position is held and averaged down by later deposits.
"""
from __future__ import annotations

from dataclasses import dataclass
from typing import Optional

import pandas as pd

from ..market.calendar import is_next_trading_day_month_end
from ..trading import Action
from .base import Context, Order, reachable_next_session
from .moving_average import StrategyI

EPSILON = 1e-9


@dataclass
class TrailingStop:
    active: bool = False
    peak: float = 0.0

    def update(self, close: float, avg_cost: float, activate: float) -> None:
        if close / avg_cost - 1 >= activate:
            self.active = True
        if self.active:
            self.peak = max(self.peak, close)

    def reset(self) -> None:
        self.active, self.peak = False, 0.0


class MainStrategy(StrategyI):
    key = "Main"
    lag = 1
    entry_rule = "收盤 < MA5，投入一半"
    add_rule = "收盤 < MA20，或月底，投入全部資本池"
    exit_rule = "獲利 +7.5% 後追蹤高點，回落 5% 全賣"
    action_names = {
        Action.BUY_TRANCHE_1: "第一批買進",
        Action.BUY_TRANCHE_2: "加碼買進",
        Action.SELL_ALL: "移動停利出場",
    }
    reason_names = {
        "MA5": "收盤跌破週線 MA5 · 投入資本池 × 0.5",
        "MA20": "收盤跌破月線 MA20 · 投入資本池全部",
        "MONTH_END": "月底資金不閒置 · 投入資本池全部",
        "TRAIL": "自高點回落超過 5% · 全數賣出",
    }

    def __init__(self, trail_activate: float = 0.075, trail_drop: float = 0.05,
                 calendar: Optional[pd.DatetimeIndex] = None) -> None:
        super().__init__()
        self.trail_activate = trail_activate
        self.trail_drop = trail_drop
        self.calendar = calendar     # only the newest day needs it; earlier days are observed

    def new_memory(self) -> TrailingStop:
        return TrailingStop()

    def observe(self, ctx: Context, bar: dict) -> None:
        if ctx.account.shares > 0:
            ctx.memory.update(bar["close"], ctx.account.avg_cost, self.trail_activate)

    def decide(self, ctx: Context, bar: dict):
        account, trail, close, date = ctx.account, ctx.memory, bar["close"], bar["date"]
        if account.holding and trail.active and close < trail.peak * (1 - self.trail_drop):
            return Order(Action.SELL_ALL, date, "TRAIL")
        if account.cash <= EPSILON:
            return None
        if not account.holding:
            return Order(Action.BUY_TRANCHE_1, date, "MA5") if close < bar["ma5"] else None
        if trail.active:
            return None
        if close < bar["ma20"]:
            return Order(Action.BUY_TRANCHE_2, date, "MA20")
        if self._month_ends_next(ctx):
            return Order(Action.BUY_TRANCHE_2, date, "MONTH_END")
        return None

    def _month_ends_next(self, ctx: Context) -> bool:
        """Is the next trading day the last one of its month?"""
        dates, following = ctx.bars["date"], ctx.index + 1
        if following == len(dates):            # future: ask the trading calendar
            return is_next_trading_day_month_end(dates.iloc[-1], self.calendar)
        if following == len(dates) - 1:
            return is_next_trading_day_month_end(dates.iloc[ctx.index], None)
        return dates.iloc[following + 1].month != dates.iloc[following].month

    def execute(self, ctx: Context, order: Order, bar: dict) -> None:
        if order.action is not Action.SELL_ALL and ctx.account.cash <= EPSILON:
            return
        super().execute(ctx, order, bar)
        if order.action is Action.SELL_ALL:
            ctx.memory.reset()

    # ---- display ----
    def next_actions(self, result) -> list[dict]:
        """Price levels that would create an order at a future close."""
        account, trail, bar = result.account, result.memory, result.last_bar
        close, ma5, ma20 = float(bar["close"]), float(bar["ma5"]), float(bar["ma20"])
        if account.shares <= 0:
            if account.cash > 0 and reachable_next_session(close, ma5):
                return [self._hint(Action.BUY_TRANCHE_1.value, "第一批買進", "收盤跌破週線 MA5", ma5,
                                   "以今日 MA5 估算；觸發後於下一交易日買進",
                                   account.cash * self.ENTRY_FRACTION)]
            return []
        if trail.active:
            return [self._hint(Action.SELL_ALL.value, "移動停利出場",
                               f"收盤低於 最高收盤 {trail.peak:.2f} × {1 - self.trail_drop:.2f}",
                               trail.peak * (1 - self.trail_drop),
                               "創新高後此出場價會跟著上移；觸發後於下一交易日賣出")]
        hints = []
        activation = account.avg_cost * (1 + self.trail_activate)
        if reachable_next_session(close, activation):
            hints.append(self._hint("TRAIL_ACTIVATE", "啟動移動停利",
                                    f"累積損益達 +{self.trail_activate * 100:.1f}%（不立即賣出）", activation,
                                    f"啟動後改追蹤最高收盤，回落 {self.trail_drop * 100:.0f}% 才出場"))
        if account.cash > 0 and reachable_next_session(close, ma20):
            hints.append(self._hint(Action.BUY_TRANCHE_2.value, "加碼買進", "收盤跌破月線 MA20", ma20,
                                    "以今日 MA20 估算；觸發後於下一交易日買進", account.cash))
        return hints

    @staticmethod
    def _hint(action, name, condition, price, note, amount=None) -> dict:
        hint = {"action": action, "action_zh": name, "condition_zh": condition,
                "trigger_price": round(price, 4), "price_note": note}
        if amount is not None:
            hint["amount"] = round(amount, 2)
        return hint
