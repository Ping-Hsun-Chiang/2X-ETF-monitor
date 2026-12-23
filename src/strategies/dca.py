"""Buy-and-hold baseline: invest every monthly deposit in the target at once, never sell."""
from __future__ import annotations

from ..trading import Action
from .base import Context, Order, Strategy


class MonthlyDca(Strategy):
    key = "DCA"
    label = "定期定額"
    family = "比較基準"
    entry_rule = "每月入金當天全部買進"
    add_rule = "下個月入金同樣全部買進"
    exit_rule = "不賣出"
    action_names = {Action.BUY_TRANCHE_2: "每月投入"}

    def decide(self, ctx: Context, bar: dict):
        if ctx.deposited_today and ctx.account.cash > 0:
            return Order(Action.BUY_TRANCHE_2, bar["date"])
        return None
