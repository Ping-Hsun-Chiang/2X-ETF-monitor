"""comparison.json: every strategy, year by year."""
from __future__ import annotations

from ..config import FIRST_COMPARISON_YEAR
from ..strategies import DailyDropStrategy, comparison_strategies
from .base import Report, TargetData, daily_rows, performance, round_rows, trade_rows


class ComparisonReport(Report):
    filename = "comparison.json"

    def build(self, data: TargetData) -> dict:
        prices = data.adjusted
        years = [int(y) for y in sorted(prices["date"].dt.year.unique()) if y >= FIRST_COMPARISON_YEAR]
        strategies = comparison_strategies()
        results = {}
        for year in years:
            in_year = prices["date"].dt.year == year
            results[str(year)] = {s.key: self._run(s, prices, in_year) for s in strategies}
        return {
            "years": years,
            "strategies": [self._rules(s) for s in strategies],
            "pivot": {y: {k: r["return_pct"] for k, r in row.items()} for y, row in results.items()},
            "results": results,
        }

    @staticmethod
    def _run(strategy, prices, in_year) -> dict:
        year_rows = prices[in_year]
        if isinstance(strategy, DailyDropStrategy):   # 每年獨立：第一天沒有「前一日跌幅」
            result = strategy.run(year_rows)
        else:                                         # 均線需要前一年的資料暖身
            history = prices[prices["date"] <= year_rows["date"].iloc[-1]]
            result = strategy.run(history, start_date=year_rows["date"].iloc[0])
        return {
            **performance(result),
            "trades": trade_rows(result, strategy.action_names),
            "rounds": round_rows(result),
            "daily": daily_rows(result),
        }

    @staticmethod
    def _rules(strategy) -> dict:
        return {
            "key": strategy.key, "family": strategy.family, "variant_of": strategy.variant_of,
            "label": strategy.label or f"策略 {strategy.key}",
            "entry": strategy.entry_rule, "add": strategy.add_rule, "exit": strategy.exit_rule,
            "fill": "隔天收盤" if strategy.lag else "當天收盤",
        }
