"""Taiwan ETF trading costs, shared by every backtest and report.

- Brokerage commission 0.1425% of the traded value, on both buys and sells
  (statutory ceiling; many brokers discount it -- set COMMISSION_DISCOUNT).
- Minimum commission per order: NT$20 is the common whole-lot minimum (many brokers
  charge as little as NT$1 for odd lots -- set MIN_COMMISSION).
- Securities transaction tax on ETFs (incl. leveraged ETFs): 0.1%, sells only.
- NHI supplementary premium: 2.11% of a single dividend payment of NT$20,000 or more.

ETF management / custody fees are already reflected in the fund's price, so they are
not charged again here. Bid-ask spread and slippage are not modelled.
"""
from __future__ import annotations

COMMISSION_RATE = 0.001425
COMMISSION_DISCOUNT = 1.0      # 1.0 = no discount, 0.6 = 6 折
MIN_COMMISSION = 20.0
ETF_SELL_TAX_RATE = 0.001
NHI_PREMIUM_RATE = 0.0211
NHI_PREMIUM_THRESHOLD = 20000.0


def commission(value: float) -> float:
    if value <= 0:
        return 0.0
    return max(MIN_COMMISSION, value * COMMISSION_RATE * COMMISSION_DISCOUNT)


def buy_shares(cash: float, price: float) -> float:
    """Shares obtained when `cash` is spent in one order, commission included in `cash`."""
    if cash <= 0:
        return 0.0
    value = cash / (1 + COMMISSION_RATE * COMMISSION_DISCOUNT)
    value = min(value, cash - MIN_COMMISSION)
    return max(value, 0.0) / price


def sell_proceeds(shares: float, price: float) -> float:
    """Cash received from selling, net of commission and transaction tax."""
    value = shares * price
    if value <= 0:
        return 0.0
    return max(value - commission(value) - value * ETF_SELL_TAX_RATE, 0.0)


def net_dividend(amount: float) -> float:
    """Cash dividend after the NHI supplementary premium (personal income tax excluded)."""
    if amount >= NHI_PREMIUM_THRESHOLD:
        return amount * (1 - NHI_PREMIUM_RATE)
    return amount
