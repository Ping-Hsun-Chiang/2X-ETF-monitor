"""Strategy I+: strategy I, but a FULL position keeps investing later deposits.

The MA20 add-on tranche can re-fire after the position is already FULL, so new monthly
money keeps averaging down while price stays below MA20 instead of sitting in the capital
pool until the +7.5% exit. Entry (MA5), exit (+7.5%), MA60 alert, funding model and
trading costs are identical to strategy I, so the backtest reuses strategy I's engine
and only swaps the decision function.
"""
from __future__ import annotations

from typing import Optional

import pandas as pd

from .backtest import BacktestResult, run_backtest
from .strategy import (
    Action,
    MONTHLY_DEPOSIT,
    PROFIT_EXIT_THRESHOLD,
    Position,
    describe_next_actions,
    next_action,
)


def next_action_i_plus(
    position: Position,
    close: float,
    ma5: float,
    ma20: float,
    ma60: float,
    avg_cost: float,
    capital_pool: float,
    ma60_already_alerted: bool = False,
    profit_exit_threshold: float = PROFIT_EXIT_THRESHOLD,
) -> Optional[Action]:
    """Strategy I's decision, plus: FULL & close < MA20 & pool > 0 → add again."""
    action = next_action(
        position, close, ma5, ma20, ma60, avg_cost, capital_pool,
        ma60_already_alerted=ma60_already_alerted,
        profit_exit_threshold=profit_exit_threshold,
    )
    # 出場優先；其次是滿倉後的再加碼（優先於 MA60 警戒提示）
    if (position is Position.FULL and close < ma20 and capital_pool > 0
            and action in (None, Action.ALERT_MA60)):
        return Action.BUY_TRANCHE_2
    return action


def describe_next_actions_i_plus(
    position: Position,
    close: float,
    ma5: float,
    ma20: float,
    ma60: float,
    avg_cost: float,
    capital_pool: float,
    ma60_already_alerted: bool = False,
) -> list[dict]:
    """Same hints as strategy I; a FULL position with idle pool also shows the MA20 add."""
    if position is Position.FULL and capital_pool > 0:
        position = Position.HALF
    return describe_next_actions(
        position, close, ma5, ma20, ma60, avg_cost, capital_pool, ma60_already_alerted)


def run_backtest_i_plus(
    df: pd.DataFrame,
    start_date: Optional[pd.Timestamp] = None,
    initial_capital: float = 0.0,
    monthly_deposit: float = MONTHLY_DEPOSIT,
    lag: int = 0,
) -> BacktestResult:
    """Strategy I+ backtest. Returns BacktestResult compatible with strategy I result."""
    return run_backtest(
        df, start_date=start_date, initial_capital=initial_capital,
        monthly_deposit=monthly_deposit, lag=lag, next_action_fn=next_action_i_plus)
