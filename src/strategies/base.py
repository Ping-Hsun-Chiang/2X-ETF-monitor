"""Backtest engine shared by every strategy (template method).

`Strategy.run` walks the price series day by day; a concrete strategy only answers
"given this account and today's bar, what should be done?" (`decide`), and may override
the small hooks below.
"""
from __future__ import annotations

from abc import ABC, abstractmethod
from dataclasses import dataclass, field
from typing import Any, Optional

import pandas as pd

from ..config import DAILY_PRICE_LIMIT_PCT, MA_LONG, MA_QUARTER, MA_SHORT, MONTHLY_DEPOSIT
from ..trading import Account, Action


def add_moving_averages(df: pd.DataFrame) -> pd.DataFrame:
    """Copy of `df` with ma5 / ma20 / ma60 columns."""
    out = df.copy()
    for name, window in (("ma5", MA_SHORT), ("ma20", MA_LONG), ("ma60", MA_QUARTER)):
        out[name] = out["close"].rolling(window).mean()
    return out


def reachable_next_session(close: float, trigger_price: float) -> bool:
    """Whether tomorrow's close could hit `trigger_price` within the daily price limit."""
    return close <= 0 or abs(trigger_price - close) / close <= DAILY_PRICE_LIMIT_PCT


@dataclass
class Order:
    action: Action
    signal_date: pd.Timestamp
    reason: str = ""


@dataclass
class Context:
    """State of one backtest run."""
    bars: pd.DataFrame
    account: Account
    memory: Any = None               # strategy-specific state (e.g. trailing stop)
    index: int = 0
    deposited_today: bool = False


@dataclass
class BacktestResult:
    bars: pd.DataFrame               # the simulated days (from start_date on)
    account: Account
    memory: Any = None
    pending: Optional[Order] = None  # decided on the last close, not yet filled
    orders: list = field(default_factory=list)   # the order behind each trade
    daily: list = field(default_factory=list)    # (date, total assets)

    @property
    def last_bar(self):
        return self.bars.iloc[-1]

    @property
    def end_date(self) -> pd.Timestamp:
        return self.last_bar["date"]

    @property
    def end_close(self) -> float:
        return float(self.last_bar["close"])

    @property
    def end_total_assets(self) -> float:
        return self.account.total_assets(self.end_close)

    @property
    def return_pct(self) -> float:
        deposits = self.account.total_deposits
        return (self.end_total_assets - deposits) / deposits * 100 if deposits else 0.0


class Strategy(ABC):
    key: str = ""
    lag: int = 0                     # 0 = fill on the signal close, 1 = on the next close
    ENTRY_FRACTION = 0.5             # 第一批投入資本池比例
    action_names = {
        Action.BUY_TRANCHE_1: "第一批買進",
        Action.BUY_TRANCHE_2: "第二批加碼",
        Action.ALERT_MA60: "MA60 警戒",
        Action.SELL_ALL: "獲利出場",
    }

    def __init__(self, lag: Optional[int] = None) -> None:
        if lag is not None:
            self.lag = lag

    def run(self, df: pd.DataFrame, start_date: Optional[pd.Timestamp] = None,
            monthly_deposit: float = MONTHLY_DEPOSIT) -> BacktestResult:
        """Simulate from `start_date`; earlier rows only warm up the indicators."""
        bars = self.prepare(df)
        if start_date is not None:
            bars = bars[bars["date"] >= pd.Timestamp(start_date)]
        bars = bars.reset_index(drop=True)

        ctx = Context(bars=bars, account=Account(), memory=self.new_memory())
        result = BacktestResult(bars=bars, account=ctx.account, memory=ctx.memory)
        pending: Optional[Order] = None

        for index, bar in enumerate(bars.to_dict("records")):
            ctx.index = index
            self.before_day(ctx, bar)
            ctx.deposited_today = ctx.account.deposit_monthly(bar["date"], monthly_deposit)

            if pending is not None:          # yesterday's order fills at today's close
                self._fill(ctx, result, pending, bar)
                pending = None

            if self.is_ready(bar):
                self.observe(ctx, bar)
                if self.lag:
                    pending = self.decide(ctx, bar)
                else:
                    self._trade_on_close(ctx, result, bar)

            result.daily.append((bar["date"], ctx.account.total_assets(bar["close"])))

        result.pending = pending
        return result

    def _trade_on_close(self, ctx: Context, result: BacktestResult, bar: dict) -> None:
        """Same-close execution: one day may hold several steps (entry then add)."""
        for _ in range(3):
            order = self.decide(ctx, bar)
            if order is None:
                return
            self._fill(ctx, result, order, bar)
            if order.action in (Action.SELL_ALL, Action.ALERT_MA60):
                return

    def _fill(self, ctx: Context, result: BacktestResult, order: Order, bar: dict) -> None:
        count = len(ctx.account.trades)
        self.execute(ctx, order, bar)
        if len(ctx.account.trades) > count:
            result.orders.append(order)

    # ---- hooks ----
    def prepare(self, df: pd.DataFrame) -> pd.DataFrame:
        return add_moving_averages(df)

    def new_memory(self) -> Any:
        return None

    def before_day(self, ctx: Context, bar: dict) -> None:
        pass

    def is_ready(self, bar: dict) -> bool:
        return True

    def observe(self, ctx: Context, bar: dict) -> None:
        pass

    @abstractmethod
    def decide(self, ctx: Context, bar: dict) -> Optional[Order]:
        """The order to place given today's close, or None."""

    def execute(self, ctx: Context, order: Order, bar: dict) -> None:
        account, date, price = ctx.account, bar["date"], bar["close"]
        if order.action is Action.SELL_ALL:
            account.sell_all(date, price)
        elif order.action is Action.ALERT_MA60:
            account.alert(date, price)
        else:
            share = self.ENTRY_FRACTION if order.action is Action.BUY_TRANCHE_1 else 1.0
            account.buy(date, price, order.action, account.cash * share)

    def average_cost(self, account: Account) -> float:
        """Cost per share shown in reports."""
        return account.avg_cost
