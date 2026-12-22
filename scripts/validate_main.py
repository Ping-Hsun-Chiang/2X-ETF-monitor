"""Out-of-sample check of strategy Main's parameters (trailing activate / drop).

Pick the best (activate, drop) on a TRAIN window only, then evaluate it on a later TEST
window it has never seen, against monthly DCA. Next-day fills, fees included.
Metric = money-weighted return (final assets / total deposits - 1).

Usage: python -m scripts.validate_main
"""
from __future__ import annotations

import itertools
import sys

import pandas as pd

sys.path.insert(0, ".")
from src.costs import buy_shares  # noqa: E402
from src.strategy_main import run_backtest_main  # noqa: E402
from src.targets import load_targets  # noqa: E402

ACTS = (0.05, 0.075, 0.10)
DROPS = (0.03, 0.04, 0.05, 0.06, 0.07, 0.08)
SPLITS = [("2021-01-01", "訓練 ~2020 → 測試 2021~今"), ("2024-01-01", "訓練 ~2023 → 測試 2024~今")]


def dca_return(df: pd.DataFrame, start: str, end: str | None = None) -> float:
    d = df[df["date"] >= pd.Timestamp(start)]
    if end:
        d = d[d["date"] <= pd.Timestamp(end)]
    ym = d["date"].dt.year * 100 + d["date"].dt.month
    first = d[ym != ym.shift()]
    shares = sum(buy_shares(20000, c) for c in first["close"])
    return shares * d["close"].iloc[-1] / (20000 * len(first)) - 1


def main_return(df: pd.DataFrame, start, end, act, drop) -> float:
    d = df[df["date"] <= pd.Timestamp(end)] if end else df
    r = run_backtest_main(d, start_date=start, trail_activate=act, trail_drop=drop, with_fees=True)
    eq = r.final_capital_pool + r.final_shares * d["close"].iloc[-1]
    return eq / sum(x.amount for x in r.deposits) - 1


def main() -> None:
    data = {t.id: pd.read_csv(t.adjusted_csv, parse_dates=["date"]) for t in load_targets()}
    for split, title in SPLITS:
        train_end = (pd.Timestamp(split) - pd.Timedelta(days=1)).strftime("%Y-%m-%d")
        score = {}
        for act, drop in itertools.product(ACTS, DROPS):
            rel = []
            for tid, df in data.items():
                start = df["date"].iloc[0]
                v = main_return(df, start, train_end, act, drop)
                rel.append((1 + v) / (1 + dca_return(df, start, train_end)) - 1)
            score[(act, drop)] = sum(rel) / len(rel)
        best = max(score, key=score.get)
        default = (0.075, 0.05)
        print(f"\n=== {title}（挑選指標：訓練期平均相對定期定額超額報酬）===")
        print(f"訓練期最佳參數：啟動 +{best[0]:.1%} / 回落 {best[1]:.0%}（超額 {score[best]:+.1%}）；"
              f"目前採用 +7.5% / 5% 在訓練期排名 "
              f"{sorted(score.values(), reverse=True).index(score[default]) + 1}/{len(score)}")
        print(f"{'標的':8s} {'定期定額':>10s} {'訓練期最佳':>10s} {'目前參數':>10s}")
        tot = {"dca": [], "best": [], "def": []}
        for tid, df in data.items():
            d = dca_return(df, split)
            b = main_return(df, split, None, *best)
            f = main_return(df, split, None, *default)
            tot["dca"].append(d); tot["best"].append(b); tot["def"].append(f)
            print(f"{tid:8s} {d:>+10.1%} {b:>+10.1%} {f:>+10.1%}")
        n = len(data)
        wins_best = sum(b > d for b, d in zip(tot["best"], tot["dca"]))
        wins_def = sum(b > d for b, d in zip(tot["def"], tot["dca"]))
        print(f"優於定期定額的標的數：訓練期最佳 {wins_best}/{n}，目前參數 {wins_def}/{n}")


if __name__ == "__main__":
    main()
