"""Report base class and the shared JSON shapes."""
from __future__ import annotations

from abc import ABC, abstractmethod
from dataclasses import dataclass
from datetime import datetime, timezone
from typing import Optional

import pandas as pd

from ..targets import Target
from ..trading import Action


@dataclass
class Market:
    """Inputs shared by all targets in one run."""
    benchmark: pd.DataFrame
    dividends: dict
    calendar: Optional[pd.DatetimeIndex]


@dataclass
class TargetData:
    target: Target
    raw: pd.DataFrame
    adjusted: pd.DataFrame
    market: Market


class Report(ABC):
    """One JSON file under docs/{id}/."""
    filename: str

    @abstractmethod
    def build(self, data: TargetData) -> dict:
        ...

    def payload(self, data: TargetData) -> dict:
        return {
            "stock_id": data.target.id,
            "as_of_date": day(data.adjusted["date"].iloc[-1]),
            **self.build(data),
            "updated_at": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
        }


def day(date: pd.Timestamp) -> str:
    return date.strftime("%Y-%m-%d")


def trade_rows(result, names: dict[Action, str]) -> list[dict]:
    return [{
        "date": day(t.date),
        "action": t.action.value,
        "action_zh": names[t.action],
        "price": round(t.price, 4),
        "invested_amount": round(t.invested_amount, 2),
    } for t in result.account.trades]


def round_rows(result) -> list[dict]:
    return [{
        "entry_date": day(r.entry_date),
        "exit_date": day(r.exit_date),
        "days_held": r.days_held,
        "total_invested": round(r.total_invested, 2),
        "total_proceeds": round(r.total_proceeds, 2),
        "pnl": round(r.pnl, 2),
        "pnl_pct": round(r.pnl_pct * 100, 2),
    } for r in result.account.rounds]


def performance(strategy, result) -> dict:
    """End-of-run figures of one backtest."""
    account, close = result.account, result.end_close
    actions = [t.action for t in account.trades]
    return {
        "total_deposits": round(account.total_deposits, 2),
        "months_deposited": len(account.deposits),
        "end_close": round(close, 4),
        "end_capital_pool": round(account.cash, 2),
        "end_shares": round(account.shares, 4),
        "end_avg_cost": round(strategy.average_cost(account), 4),
        "end_market_value": round(account.market_value(close), 2),
        "end_total_assets": round(result.end_total_assets, 2),
        "return_pct": round(result.return_pct, 2),
        "num_buys": sum(a in (Action.BUY_TRANCHE_1, Action.BUY_TRANCHE_2) for a in actions),
        "num_sells": actions.count(Action.SELL_ALL),
        "num_completed_rounds": len(account.rounds),
    }


def daily_rows(result) -> list[dict]:
    return [{"date": day(d), "total_assets": round(v, 2)} for d, v in result.daily]
