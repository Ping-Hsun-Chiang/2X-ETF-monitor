"""Rules that must not change by accident. Run: python -m unittest"""
import unittest

import pandas as pd

from src.strategies import MainStrategy, MonthlyDca, StrategyI, StrategyIPlus
from src.trading import Action, Position
from src.trading.costs import buy_shares, sell_proceeds


def prices(closes, start="2025-01-02"):
    return pd.DataFrame({"date": pd.bdate_range(start, periods=len(closes)), "close": closes})


# 60 flat days warm up the moving averages, then a dip, a rally and a pullback
WARM_UP = [100.0] * 60
DIP = [95.0, 90.0, 90.0]


class CostTests(unittest.TestCase):
    def test_minimum_commission(self):
        self.assertAlmostEqual(buy_shares(1000, 10), (1000 - 20) / 10)

    def test_sell_pays_commission_and_tax(self):
        self.assertAlmostEqual(sell_proceeds(1000, 100), 100_000 * (1 - 0.001425 - 0.001))


class StrategyTests(unittest.TestCase):
    def test_open_holding_is_valued_net_of_selling_costs(self):
        result = MonthlyDca().run(prices([100.0]))
        shares = result.account.shares
        self.assertAlmostEqual(result.end_total_assets, sell_proceeds(shares, 100.0))
        self.assertLess(result.return_pct, -0.2)   # buy fee + sell fee + tax, price unchanged

    def test_dca_invests_every_deposit(self):
        result = MonthlyDca().run(prices([100.0] * 45))
        self.assertEqual(result.account.cash, 0)
        self.assertEqual(len(result.account.trades), len(result.account.deposits))

    def test_main_fills_on_the_next_close(self):
        result = MainStrategy().run(prices(WARM_UP + DIP))
        first, order = result.account.trades[0], result.orders[0]
        self.assertGreater(first.date, order.signal_date)
        self.assertEqual(first.price, 90.0)

    def test_main_sells_only_after_pullback_from_peak(self):
        rally = [100.0, 110.0, 120.0]
        holding = MainStrategy().run(prices(WARM_UP + DIP + rally))
        self.assertEqual(holding.account.rounds, [])
        self.assertTrue(holding.memory.active)
        sold = MainStrategy().run(prices(WARM_UP + DIP + rally + [112.0, 112.0]))
        self.assertEqual(len(sold.account.rounds), 1)
        self.assertEqual(sold.account.position, Position.CASH)

    def test_only_i_plus_invests_new_money_when_full(self):
        falling = WARM_UP + [100.0 - i for i in range(1, 41)]
        adds = lambda s: sum(t.action is Action.BUY_TRANCHE_2 for t in s.run(prices(falling)).account.trades)  # noqa: E731
        self.assertEqual(adds(StrategyI()), 1)
        self.assertGreater(adds(StrategyIPlus()), 1)


if __name__ == "__main__":
    unittest.main()
