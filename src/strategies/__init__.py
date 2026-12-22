"""Every strategy of the project. Pages list them in the order given here."""
from .base import BacktestResult, Order, Strategy, add_moving_averages
from .daily_drop import DailyDropStrategy
from .dca import DividendReinvestingDca, MonthlyDca
from .main import MainStrategy
from .moving_average import StrategyI, StrategyIPlus


def strategy_iii(refire: bool = False, lag=None) -> DailyDropStrategy:
    return DailyDropStrategy("III+" if refire else "III", 1.0, 3.0, 3.0, refire=refire, lag=lag)


def comparison_strategies() -> list[Strategy]:
    """Strategies shown side by side on the comparison page."""
    return [
        MainStrategy(),
        StrategyI(),
        StrategyIPlus(),
        DailyDropStrategy("II", 1.0, 3.0, 2.0),
        strategy_iii(),
        strategy_iii(refire=True),
        DailyDropStrategy("IV", 1.5, 3.5, 2.0),
        DailyDropStrategy("V", 1.5, 3.5, 3.0),
    ]


__all__ = [
    "BacktestResult", "DailyDropStrategy", "DividendReinvestingDca", "MainStrategy", "MonthlyDca",
    "Order", "Strategy", "StrategyI", "StrategyIPlus", "add_moving_averages",
    "comparison_strategies", "strategy_iii",
]
