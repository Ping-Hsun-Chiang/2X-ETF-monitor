"""Entry point of the scheduled job.

Usage: python -m src.daily_update [--ticker 00631L]
"""
from __future__ import annotations

import argparse

from .pipeline import DailyUpdate
from .targets import get_target


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--ticker", help="Only update this target (default: all in targets.json)")
    args = parser.parse_args()
    DailyUpdate([get_target(args.ticker)] if args.ticker else None).run()


if __name__ == "__main__":
    main()
