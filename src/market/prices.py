"""Price series: split adjustment and CSV storage."""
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


def save_csv(df: pd.DataFrame, path: Path) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    out = df.copy()
    out["date"] = out["date"].dt.strftime("%Y-%m-%d")
    out.to_csv(path, index=False)
