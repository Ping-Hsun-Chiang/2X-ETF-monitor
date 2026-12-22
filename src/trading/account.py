"""The capital-pool account every strategy trades through."""
from __future__ import annotations

from dataclasses import dataclass
from enum import Enum
from typing import Optional

import pandas as pd

from .costs import buy_shares, sell_proceeds


class Position(str, Enum):
    CASH = "CASH"
    HALF = "HALF"
    FULL = "FULL"


class Action(str, Enum):
    BUY_TRANCHE_1 = "BUY_TRANCHE_1"   # 空手 → 半倉
    BUY_TRANCHE_2 = "BUY_TRANCHE_2"   # 投入全部資本池 → 滿倉
    ALERT_MA60 = "ALERT_MA60"         # 跌破季線：純訊號，不交易
    SELL_ALL = "SELL_ALL"             # 全數出場


@dataclass
class Trade:
    date: pd.Timestamp
    action: Action
    price: float
    capital_before: float
    capital_after: float
    shares_before: float
    shares_after: float
    avg_cost_before: float
    avg_cost_after: float
    invested_amount: float            # 正 = 投入，負 = 出場返還


@dataclass
class Round:
    """One completed entry-to-exit cycle."""
    entry_date: pd.Timestamp
    exit_date: pd.Timestamp
    initial_capital: float            # 本輪進場前的資本池
    total_invested: float
    total_proceeds: float
    entry_avg_price: float
    exit_price: float
    position_taken: Position
    ma60_alerted: bool
    capital_after: float

    @property
    def days_held(self) -> int:
        return (self.exit_date - self.entry_date).days

    @property
    def pnl(self) -> float:
        return self.total_proceeds - self.total_invested

    @property
    def pnl_pct(self) -> float:
        return self.pnl / self.total_invested if self.total_invested else 0.0


@dataclass
class Deposit:
    date: pd.Timestamp
    amount: float
    capital_after: float


class Account:
    """Cash pool + holding. Trading costs are applied here and nowhere else."""

    def __init__(self) -> None:
        self.cash = 0.0
        self.shares = 0.0
        self.avg_cost = 0.0
        self.position = Position.CASH
        self.trades: list[Trade] = []
        self.rounds: list[Round] = []
        self.deposits: list[Deposit] = []
        self._month: Optional[tuple[int, int]] = None
        self._reset_round()

    def _reset_round(self) -> None:
        self.entry_date: Optional[pd.Timestamp] = None
        self.round_initial_capital = 0.0
        self.round_invested = 0.0
        self.round_position = Position.CASH
        self.ma60_alerted = False

    # ---- queries ----
    @property
    def holding(self) -> bool:
        return self.position is not Position.CASH

    @property
    def total_deposits(self) -> float:
        return sum(d.amount for d in self.deposits)

    def market_value(self, price: float) -> float:
        """What selling the holding now would actually return (commission and tax deducted),
        so open and closed positions are valued on the same basis."""
        return sell_proceeds(self.shares, price)

    def total_assets(self, price: float) -> float:
        return self.cash + self.market_value(price)

    # ---- operations ----
    def deposit_monthly(self, date: pd.Timestamp, amount: float) -> bool:
        """Deposit once per calendar month, on its first traded day. Returns whether it did."""
        month = (date.year, date.month)
        if month == self._month:
            return False
        self._month = month
        self.cash += amount
        self.deposits.append(Deposit(date, amount, self.cash))
        return True

    def buy(self, date: pd.Timestamp, price: float, action: Action, amount: float) -> None:
        before = (self.cash, self.shares, self.avg_cost)
        if self.shares <= 0:
            self.entry_date = date
            self.round_initial_capital = self.cash
            self.round_invested = 0.0
        new_shares = buy_shares(amount, price)
        self.avg_cost = (self.avg_cost * self.shares + amount) / (self.shares + new_shares)
        self.shares += new_shares
        self.cash -= amount
        self.round_invested += amount
        self.position = Position.HALF if action is Action.BUY_TRANCHE_1 else Position.FULL
        self.round_position = self.position
        self._record(date, price, action, before, amount)

    def sell_all(self, date: pd.Timestamp, price: float) -> None:
        before = (self.cash, self.shares, self.avg_cost)
        proceeds = sell_proceeds(self.shares, price)
        self.cash += proceeds
        self.rounds.append(Round(
            entry_date=self.entry_date, exit_date=date,
            initial_capital=self.round_initial_capital,
            total_invested=self.round_invested, total_proceeds=proceeds,
            entry_avg_price=self.avg_cost, exit_price=price,
            position_taken=self.round_position, ma60_alerted=self.ma60_alerted,
            capital_after=self.cash,
        ))
        self.shares = self.avg_cost = 0.0
        self.position = Position.CASH
        self._reset_round()
        self._record(date, price, Action.SELL_ALL, before, -proceeds)

    def alert(self, date: pd.Timestamp, price: float) -> None:
        self.ma60_alerted = True
        self._record(date, price, Action.ALERT_MA60, (self.cash, self.shares, self.avg_cost), 0.0)

    def split(self, ratio: float) -> None:
        """A stock split multiplies the shares held."""
        self.shares *= ratio
        self.avg_cost /= ratio

    def _record(self, date, price, action, before, invested) -> None:
        cash, shares, avg_cost = before
        self.trades.append(Trade(
            date=date, action=action, price=price,
            capital_before=cash, capital_after=self.cash,
            shares_before=shares, shares_after=self.shares,
            avg_cost_before=avg_cost, avg_cost_after=self.avg_cost,
            invested_amount=invested,
        ))
