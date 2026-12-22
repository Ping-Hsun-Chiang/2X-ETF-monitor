"""Price series: split adjustment, split detection and CSV storage."""
from __future__ import annotations

from pathlib import Path
from typing import Optional

import pandas as pd


def adjust_for_split(df: pd.DataFrame, split_date: Optional[pd.Timestamp] = None,
                     ratio: float = 1.0) -> pd.DataFrame:
    """Divide pre-split closes by `ratio` so the series is continuous across the split."""
    out = df.copy()
    if split_date is not None:
        out.loc[out["date"] < split_date, "close"] /= ratio
    return out


def detect_splits(df: pd.DataFrame, threshold_pct: float = -30.0) -> list[dict]:
    """Find splits as extreme one-day drops. `ratio` is None unless it is a clean integer."""
    changes = df["close"].pct_change() * 100
    events = []
    for index in df.index[changes < threshold_pct]:
        pct = float(changes[index])
        raw_ratio = 1 / (1 + pct / 100)
        ratio = round(raw_ratio)
        events.append({
            "date": df.at[index, "date"].strftime("%Y-%m-%d"),
            "close": round(float(df.at[index, "close"]), 4),
            "change_pct": round(pct, 2),
            "ratio": ratio if ratio >= 2 and abs(ratio - raw_ratio) < 0.15 else None,
            "ratio_float": round(raw_ratio, 3),
        })
    return events


def save_csv(df: pd.DataFrame, path: Path) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    out = df.copy()
    out["date"] = out["date"].dt.strftime("%Y-%m-%d")
    out.to_csv(path, index=False)
