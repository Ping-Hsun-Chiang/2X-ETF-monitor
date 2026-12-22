"""Fetch data and rebuild every report."""
from __future__ import annotations

import json
from pathlib import Path

import pandas as pd

from . import site
from .config import DATA_DIR, LONG_RUN_START_DATE
from .market.calendar import load_calendar, refresh_calendar
from .market.finmind import fetch_cash_dividends, fetch_daily_close
from .market.prices import adjust_for_split, save_csv
from .reports import ALL_REPORTS, Market, TargetData
from .targets import Target, benchmark_id, load_targets


def write_json(payload: dict, path: Path) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(payload, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")


class DailyUpdate:
    """One run: shared market data once, then every target. A failing target keeps its
    previous data and does not block the others."""

    def __init__(self, targets: list[Target] | None = None, reports=ALL_REPORTS) -> None:
        self.targets = targets or load_targets()
        self.reports = reports

    def run(self) -> list[str]:
        """Returns the ids of the targets that failed."""
        site.sync(load_targets())
        market = self.load_market()
        failures = []
        for target in self.targets:
            print(f"\n=== {target.id} ===")
            try:
                self.update_target(target, market)
            except Exception as e:
                failures.append(target.id)
                print(f"  ✗ 更新失敗（保留舊資料）：{e}")
        print(f"\n更新完成：{len(self.targets) - len(failures)}/{len(self.targets)} 個標的成功。")
        return failures

    def load_market(self) -> Market:
        refresh_calendar()      # 失敗時沿用快取
        return Market(
            benchmark=self.load_benchmark(),
            dividends=fetch_cash_dividends(benchmark_id(), LONG_RUN_START_DATE.strftime("%Y-%m-%d")),
            calendar=load_calendar(),
        )

    def load_benchmark(self) -> pd.DataFrame:
        ticker = benchmark_id()
        cache = DATA_DIR / "_shared" / f"{ticker}_raw.csv"
        try:
            prices = fetch_daily_close(stock_id=ticker, start_date="2020-12-01")
            save_csv(prices, cache)
            return prices
        except Exception as e:
            if not cache.exists():
                raise
            print(f"  {ticker} 抓取失敗，改用快取：{e}")
            return pd.read_csv(cache, parse_dates=["date"])

    def update_target(self, target: Target, market: Market) -> None:
        raw = fetch_daily_close(stock_id=target.id, start_date=target.listing_date)
        adjusted = adjust_for_split(raw, split_date=target.split_date_ts, ratio=target.split_ratio)
        save_csv(raw, target.raw_csv)
        save_csv(adjusted, target.adjusted_csv)

        data = TargetData(target, raw, adjusted, market)
        # build everything before writing, so a failure never leaves a half-updated target
        payloads = [(report.filename, report.payload(data)) for report in self.reports]
        for filename, payload in payloads:
            write_json(payload, target.docs_dir / filename)

        status = dict(payloads)["latest_main.json"]
        print(f"  {status['date']} 收盤 {status['close']}｜{status['position_zh']}｜{status['signal_zh']}")
