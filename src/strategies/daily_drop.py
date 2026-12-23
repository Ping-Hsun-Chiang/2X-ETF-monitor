"""Strategies II-V and III+: buy after a one-day drop, sell at a fixed profit."""
from __future__ import annotations

from typing import Optional

import pandas as pd

from ..trading import Action, Position
from .base import Context, Order, Strategy


class DailyDropStrategy(Strategy):
    family = "單日跌幅類"

    def __init__(self, key: str, drop1: float, drop2: float, exit_pct: float,
                 refire: bool = False, lag: Optional[int] = None) -> None:
        super().__init__(lag)
        self.key = key
        self.variant_of = key.rstrip("+") if refire else ""
        self.drop1, self.drop2, self.exit_pct = drop1, drop2, exit_pct
        self.add_positions = (Position.HALF, Position.FULL) if refire else (Position.HALF,)
        if refire:
            self.action_names = {**Strategy.action_names, Action.BUY_TRANCHE_2: "加碼買進"}
        self.entry_rule = f"單日跌 > {drop1:g}%，投入一半"
        self.add_rule = (f"單日跌 > {drop2:g}% 就投入，滿倉後仍可加碼" if refire
                         else f"單日跌 > {drop2:g}%，投入剩餘（一輪一次）")
        self.exit_rule = f"獲利 +{exit_pct:g}% 全賣"

    def prepare(self, df: pd.DataFrame) -> pd.DataFrame:
        out = super().prepare(df)
        previous = out["close"].shift(1)
        out["drop_pct"] = ((previous - out["close"]) / previous * 100).fillna(0.0)
        return out

    def decide(self, ctx: Context, bar: dict):
        account, close, date, drop = ctx.account, bar["close"], bar["date"], bar["drop_pct"]
        if account.holding and (close / account.avg_cost - 1) * 100 >= self.exit_pct:
            return Order(Action.SELL_ALL, date)
        if account.position in self.add_positions and drop > self.drop2 and account.cash > 0:
            return Order(Action.BUY_TRANCHE_2, date)
        if not account.holding and drop > self.drop1 and account.cash > 0:
            return Order(Action.BUY_TRANCHE_1, date)
        return None
