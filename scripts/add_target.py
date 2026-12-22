"""Scaffold a new target: register it in targets.json and set up its docs/ folder.

Usage:
  python scripts/add_target.py <id> <name> <listing_date> [--split-date YYYY-MM-DD --split-ratio N]

Example:
  python scripts/add_target.py 00670L "富邦台灣加權正2" 2019-04-01

After this script finishes, generate the data with:
  python -m src.daily_update --ticker <id>

From then on the daily GitHub Actions workflow picks up the new target automatically.
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from src import site  # noqa: E402
from src.config import TARGETS_JSON  # noqa: E402
from src.targets import load_targets  # noqa: E402


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("id", help="Ticker id, e.g. 00631L")
    parser.add_argument("name", help="Chinese display name, e.g. 元大台灣50正2")
    parser.add_argument("listing_date", help="YYYY-MM-DD")
    parser.add_argument("--split-date", default=None, help="YYYY-MM-DD, omit if the target never split")
    parser.add_argument("--split-ratio", type=float, default=1.0)
    args = parser.parse_args()

    config = json.loads(TARGETS_JSON.read_text(encoding="utf-8"))
    if any(t["id"] == args.id for t in config["targets"]):
        raise SystemExit(f"'{args.id}' already exists in targets.json")

    config["targets"].append({
        "id": args.id,
        "name": args.name,
        "listing_date": args.listing_date,
        "split_date": args.split_date,
        "split_ratio": args.split_ratio,
    })
    TARGETS_JSON.write_text(json.dumps(config, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(f"已加入 targets.json：{args.id}")

    site.sync(load_targets())
    print(f"已建立前端頁面：docs/{args.id}/")
    print(f"\n接下來請執行：python -m src.daily_update --ticker {args.id}")
    print("完成後 commit + push，之後每日排程會自動更新這個標的。")


if __name__ == "__main__":
    main()
