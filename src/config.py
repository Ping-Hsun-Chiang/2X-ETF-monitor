"""Project-wide paths and investment parameters."""
from __future__ import annotations

from pathlib import Path

import pandas as pd

PROJECT_ROOT = Path(__file__).resolve().parents[1]
TARGETS_JSON = PROJECT_ROOT / "targets.json"
DATA_DIR = PROJECT_ROOT / "data"
DOCS_DIR = PROJECT_ROOT / "docs"

MA_SHORT = 5       # 週線
MA_LONG = 20       # 月線
MA_QUARTER = 60    # 季線

MONTHLY_DEPOSIT = 20_000.0                     # 每月第一個交易日入金
LIVE_START_DATE = pd.Timestamp("2026-07-13")   # 實盤模擬起始日
FIRST_COMPARISON_YEAR = 2021                   # 策略對照的第一年
LONG_RUN_START_DATE = pd.Timestamp("2021-01-01")  # 持續投入比較的起點

# 2x 槓桿 ETF 單日漲跌幅限制 ±20%，用於判斷提示價位下一交易日是否可能觸及
DAILY_PRICE_LIMIT_PCT = 0.20
