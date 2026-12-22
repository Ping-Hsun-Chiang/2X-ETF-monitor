"""Strategies I and I+: buy below the moving averages, sell at a fixed profit."""
from __future__ import annotations

import pandas as pd

from ..trading import Action, Position
from .base import Context, Order, Strategy


class StrategyI(Strategy):
    key = "I"
    family = "均線類"
    profit_exit = 0.075                  # 累積損益 +7.5% 出場
    add_positions = (Position.HALF,)     # 哪些部位狀態可以加碼
    entry_rule = "收盤 < MA5，投入一半"
    add_rule = "收盤 < MA20，投入剩餘（一輪一次）"
    exit_rule = "獲利 +7.5% 全賣"

    def is_ready(self, bar: dict) -> bool:
        return not (pd.isna(bar["ma5"]) or pd.isna(bar["ma20"]) or pd.isna(bar["ma60"]))

    def decide(self, ctx: Context, bar: dict):
        account, close, date = ctx.account, bar["close"], bar["date"]
        if account.holding and (close - account.avg_cost) / account.avg_cost >= self.profit_exit:
            return Order(Action.SELL_ALL, date)
        if account.position in self.add_positions and close < bar["ma20"] and account.cash > 0:
            return Order(Action.BUY_TRANCHE_2, date)
        if not account.holding and close < bar["ma5"] and account.cash > 0:
            return Order(Action.BUY_TRANCHE_1, date)
        if account.holding and close < bar["ma60"] and not account.ma60_alerted:
            return Order(Action.ALERT_MA60, date)
        return None


class StrategyIPlus(StrategyI):
    """Strategy I, but a FULL position keeps investing later deposits below MA20."""
    key = "I+"
    add_positions = (Position.HALF, Position.FULL)
    entry_rule = "同策略 I"
    add_rule = "收盤 < MA20 就投入，滿倉後仍可加碼"
    action_names = {**StrategyI.action_names, Action.BUY_TRANCHE_2: "加碼買進"}
