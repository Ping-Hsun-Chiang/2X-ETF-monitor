"""Signal page and landing page data: today's order, live simulation, price history."""
from __future__ import annotations

import pandas as pd

from ..config import LIVE_START_DATE
from ..strategies import MainStrategy, MonthlyDca, add_moving_averages
from ..trading import Action, Position
from .base import Report, TargetData, day, round_rows, trade_rows

POSITION_ZH = {Position.CASH: "空手", Position.HALF: "半倉", Position.FULL: "滿倉"}


def run_live_main(data: TargetData):
    strategy = MainStrategy(calendar=data.market.calendar)
    return strategy, strategy.run(data.adjusted, start_date=LIVE_START_DATE)


class StatusReport(Report):
    """latest_main.json: the order to place on the NEXT trading day."""
    filename = "latest_main.json"

    def build(self, data: TargetData) -> dict:
        strategy, result = run_live_main(data)
        account, trail, bar = result.account, result.memory, result.last_bar
        close = result.end_close
        order = self._order(strategy, result)
        amount = f" · 約 {order['amount']:,.0f} 元" if order and order["amount"] else ""
        pnl = account.market_value(close) - account.avg_cost * account.shares
        return {
            "date": day(result.end_date),
            "close": round(close, 4),
            **{key: round(float(bar[key]), 4) for key in ("ma5", "ma20", "ma60")},
            "position": account.position.value,
            "position_zh": POSITION_ZH[account.position],
            "signal": order["action"] if order else "NONE",
            "signal_zh": f"明日{order['action_zh']}（{order['reason_zh']}{amount}）" if order else "明日無委託",
            "pending_note": order["note"] if order else "",
            "pending_order": order,
            "trail_status_zh": self._trail_status(strategy, result),
            "trail_active": trail.active,
            "trail_peak": round(trail.peak, 4),
            "shares": round(account.shares, 4),
            "avg_cost": round(account.avg_cost, 4),
            "capital_pool": round(account.cash, 2),
            "total_assets": round(result.end_total_assets, 2),
            "current_pnl": round(pnl, 2),
            "current_pnl_pct": round(pnl / (account.avg_cost * account.shares) * 100, 2) if account.shares > 0 else 0.0,
            "next_actions": strategy.next_actions(result),
            "live_start_date": day(LIVE_START_DATE),
        }

    @staticmethod
    def _order(strategy, result) -> dict | None:
        pending, account = result.pending, result.account
        if pending is None:
            return None
        selling = pending.action is Action.SELL_ALL
        share = strategy.ENTRY_FRACTION if pending.action is Action.BUY_TRANCHE_1 else 1.0
        note = "訊號依今日收盤判定，請於下一個交易日下單"
        if not selling:
            note += "（若下個月第一個交易日才成交，該月新入金也會一併投入）"
        return {
            "action": pending.action.value,
            "action_zh": strategy.action_names[pending.action],
            "reason": pending.reason,
            "reason_zh": strategy.reason_names[pending.reason],
            "signal_date": day(pending.signal_date),
            "amount": None if selling else round(account.cash * share, 2),
            "shares": round(account.shares, 4) if selling else None,
            "note": note,
        }

    @staticmethod
    def _trail_status(strategy, result) -> str:
        account, trail = result.account, result.memory
        executed = [f"{strategy.action_names[t.action]} @ {t.price:.2f}"
                    for t in account.trades if t.date == result.end_date]
        text = f"今日已成交：{'、'.join(executed)}。" if executed else ""
        if account.shares <= 0:
            return text
        if trail.active:
            stop = trail.peak * (1 - strategy.trail_drop)
            return text + f"移動停利追蹤中：最高收盤 {trail.peak:.2f}，收盤低於 {stop:.2f} 即於隔日出場"
        target = account.avg_cost * (1 + strategy.trail_activate)
        return text + (f"移動停利未啟動：收盤達 {target:.2f}"
                       f"（均價 +{strategy.trail_activate * 100:.1f}%）後開始追蹤")


class LiveTradesReport(Report):
    """Live simulation since LIVE_START_DATE for one strategy."""

    def build(self, data: TargetData) -> dict:
        strategy, result = self.run(data)
        account, close = result.account, result.end_close
        rounds = round_rows(result)
        avg_cost = strategy.average_cost(account)
        current = None
        if account.shares > 0:
            pnl = account.market_value(close) - avg_cost * account.shares
            current = {
                "entry_date": day(account.entry_date),
                "shares": round(account.shares, 4),
                "avg_cost": round(avg_cost, 4),
                "total_invested": round(account.round_invested, 2),
                "market_value": round(account.market_value(close), 2),
                "current_pnl": round(pnl, 2),
                "current_pnl_pct": round(pnl / (avg_cost * account.shares) * 100, 2),
                "position_taken": account.position.value,
            }
        return {
            "strategy": strategy.key,
            "live_start_date": day(LIVE_START_DATE),
            "summary": {
                "num_completed_rounds": len(rounds),
                "total_realized_pnl": round(sum(r["pnl"] for r in rounds), 2),
                "total_deposits": round(account.total_deposits, 2),
                "capital_pool": round(account.cash, 2),
                "market_value": round(account.market_value(close), 2),
                "total_assets": round(result.end_total_assets, 2),
                "current_open_pnl": current["current_pnl"] if current else 0.0,
            },
            "trades": self.trades(strategy, result),
            "rounds": rounds,
            "current_round": current,
        }

    def run(self, data: TargetData):
        raise NotImplementedError

    def trades(self, strategy, result) -> list[dict]:
        return trade_rows(result, strategy.action_names)


class MainLiveTradesReport(LiveTradesReport):
    filename = "live_trades_main.json"

    def run(self, data: TargetData):
        return run_live_main(data)

    def trades(self, strategy, result) -> list[dict]:
        rows = super().trades(strategy, result)
        for row, order in zip(rows, result.orders):
            row["action_zh"] += f"（{order.signal_date.strftime('%m/%d')} 訊號）"
        return rows


class DcaLiveTradesReport(LiveTradesReport):
    filename = "live_trades_dca.json"

    def run(self, data: TargetData):
        strategy = MonthlyDca()
        return strategy, strategy.run(data.adjusted, start_date=LIVE_START_DATE)


class HistoryReport(Report):
    """history.json: one chart segment per year, on raw (traded) prices. A split year is
    cut in two, and moving averages never span the split."""
    filename = "history.json"

    def build(self, data: TargetData) -> dict:
        split = data.target.split_date_ts
        if split is None:
            return {"segments": self._years(data.raw)}
        before, after = data.raw[data.raw["date"] < split], data.raw[data.raw["date"] >= split]
        return {"segments": self._years(before, split.year, "pre", "分割前")
                + self._years(after, split.year, "post", "分割後")}

    def _years(self, df: pd.DataFrame, split_year=None, side="", label="") -> list[dict]:
        with_ma = add_moving_averages(df)
        segments = []
        for year, rows in with_ma.groupby(with_ma["date"].dt.year):
            key, title = str(year), str(year)
            if year == split_year:
                key, title = f"{year}_{side}_split", f"{year} {label}"
            series = self._series(rows)
            segments.append({"key": key, "label": title, "start_date": series[0]["date"],
                             "end_date": series[-1]["date"], "count": len(series), "series": series})
        return segments

    @staticmethod
    def _series(df: pd.DataFrame) -> list[dict]:
        df = df.assign(change_pct=df["close"].pct_change() * 100)
        number = lambda v: None if pd.isna(v) else round(float(v), 4)  # noqa: E731
        return [{"date": day(row["date"]),
                 **{k: number(row[k]) for k in ("close", "ma5", "ma20", "ma60", "change_pct")}}
                for row in df.to_dict("records")]
