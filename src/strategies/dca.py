"""Buy-and-hold baselines: invest every monthly deposit at once and never sell."""
from __future__ import annotations

from ..market.prices import detect_splits
from ..trading import Account, Action
from ..trading.costs import net_dividend
from .base import Context, Order, Strategy


class MonthlyDca(Strategy):
    key = "DCA"
    action_names = {Action.BUY_TRANCHE_2: "每月投入"}

    def decide(self, ctx: Context, bar: dict):
        if ctx.deposited_today and ctx.account.cash > 0:
            return Order(Action.BUY_TRANCHE_2, bar["date"])
        return None

    def average_cost(self, account: Account) -> float:
        """Own money per share (reinvested dividends are not counted as cost)."""
        return account.total_deposits / account.shares if account.shares > 0 else 0.0


class DividendReinvestingDca(MonthlyDca):
    """DCA on a raw (un-adjusted) price series: applies splits to the shares held and
    reinvests cash dividends with the next monthly deposit."""

    def __init__(self, dividends: dict) -> None:
        super().__init__()
        self.dividends = dividends       # {ex-date: cash per share}

    def run(self, df, start_date=None, **kwargs):
        window = df if start_date is None else df[df["date"] >= start_date]
        self.splits = {s["date"]: s["ratio"] for s in detect_splits(window) if s["ratio"]}
        return super().run(df, start_date=start_date, **kwargs)

    def new_memory(self) -> dict:
        return {"dividends": [], "splits": []}

    def before_day(self, ctx: Context, bar: dict) -> None:
        account, date = ctx.account, bar["date"]
        if account.shares <= 0:
            return
        day = date.strftime("%Y-%m-%d")
        if day in self.splits:
            before = account.shares
            account.split(self.splits[day])
            ctx.memory["splits"].append({
                "date": day, "ratio": f"1:{self.splits[day]}",
                "shares_before": round(before, 4), "shares_after": round(account.shares, 4),
            })
        if date in self.dividends:
            amount = net_dividend(account.shares * self.dividends[date])
            account.cash += amount
            ctx.memory["dividends"].append({
                "date": day, "cash_per_share": self.dividends[date],
                "shares_at_ex_date": round(account.shares, 4), "dividend_received": round(amount, 2),
            })
