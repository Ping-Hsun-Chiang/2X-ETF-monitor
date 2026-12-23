"""dca_comparison.json: keep investing 20K a month since 2021, six ways."""
from __future__ import annotations

from ..config import LONG_RUN_START_DATE, MONTHLY_DEPOSIT
from ..strategies import MainStrategy, MonthlyDca, StrategyI, StrategyIPlus, strategy_iii
from .base import Report, TargetData, daily_rows, day, performance

NEXT_DAY = "**隔天成交**：收盤出訊號、下一個交易日收盤價成交（已扣手續費與證交稅）"


class LongRunReport(Report):
    """Scenarios A-F, listed in page order. Strategies fill on the next day here."""
    filename = "dca_comparison.json"

    def build(self, data: TargetData) -> dict:
        target = data.target.id
        return {
            "start_date": day(LONG_RUN_START_DATE),
            "monthly_deposit": MONTHLY_DEPOSIT,
            "scenarios": [
                self._scenario("A", "benchmark", f"定期定額 {target}", MonthlyDca(), data.adjusted, [
                    f"每月第 1 個交易日、把 20,000 全部投入 {target}",
                    "不停損、不停利、單純累積持股（分割還原後）",
                    "已扣買進手續費 0.1425%（最低 20 元）",
                ]),
                self._scenario("B", "main", "策略 Main", MainStrategy(calendar=data.market.calendar),
                               data.adjusted, [
                                   "MA5 / MA20 進場加碼、月底資金全投入、+7.5% 後移動停利回落 5% 出場",
                                   "有持股時資金不閒置",
                                   NEXT_DAY,
                               ]),
                self._scenario("C", "other", "策略 I", StrategyI(lag=1), data.adjusted,
                               ["MA5 / MA20 進場加碼、+7.5% 全賣", NEXT_DAY]),
                self._scenario("D", "other", "策略 I+", StrategyIPlus(lag=1), data.adjusted,
                               ["同策略 I，但滿倉後新入金在收盤 < MA20 時照樣加碼", NEXT_DAY]),
                self._scenario("E", "other", "策略 III", strategy_iii(lag=1), data.adjusted,
                               ["單日跌 1% / 3% 進場加碼、+3% 全賣", NEXT_DAY]),
                self._scenario("F", "other", "策略 III+", strategy_iii(refire=True, lag=1), data.adjusted,
                               ["同策略 III，但滿倉後新入金在單日跌幅 > 3% 時照樣加碼", NEXT_DAY]),
            ],
        }

    @staticmethod
    def _scenario(key, group, name, strategy, prices, description) -> dict:
        result = strategy.run(prices, start_date=LONG_RUN_START_DATE)
        scenario = {
            "key": key, "group": group, "name": name, "description": description,
            "sells": not isinstance(strategy, MonthlyDca),
            **performance(result),
            "daily": daily_rows(result),
        }
        return scenario
