"""annual.json: each calendar year run independently, strategy Main vs monthly DCA."""
from __future__ import annotations

from ..strategies import MainStrategy, MonthlyDca
from .base import Report, TargetData, day, performance, trade_rows


class AnnualReport(Report):
    filename = "annual.json"

    def build(self, data: TargetData) -> dict:
        strategies = (MainStrategy(), MonthlyDca())
        return {
            "strategies": {s.key: self._years(s, data.adjusted) for s in strategies},
            "cumulative": {s.key: self._cumulative(s, data.adjusted) for s in strategies},
        }

    @staticmethod
    def _cumulative(strategy, prices) -> dict:
        """One uninterrupted run since listing (years are not reset)."""
        return {"start_date": day(prices["date"].iloc[0]), **performance(strategy.run(prices))}

    @staticmethod
    def _years(strategy, prices) -> list[dict]:
        segments = []
        for year, rows in prices.groupby(prices["date"].dt.year):
            start, end = rows["date"].iloc[0], rows["date"].iloc[-1]
            result = strategy.run(prices[prices["date"] <= end], start_date=start)
            segments.append({
                "key": str(year), "label": str(year),
                "start_date": day(start), "end_date": day(end),
                **performance(result),
                "trades": trade_rows(result, strategy.action_names),
            })
        return segments
