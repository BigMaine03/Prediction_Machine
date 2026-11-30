"""Check that the fast prediction path gives the same numbers as the full one.

Runs the next UFC card through predict_event() three ways and compares them:
  1. full   - features computed on the whole database (the old way)
  2. fast   - features computed on card fighters + their past opponents only
  3. warm   - fast again, with fight history and models already cached

Usage (from the repo root):
  python Models/check_speedup.py
  python Models/check_speedup.py --index 1      # a later upcoming card
  python Models/check_speedup.py --hybrid
"""

import argparse
import contextlib
import io
import os
import sys
import time

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from Database.db import get_connection  # noqa: E402
from Models import predict_card  # noqa: E402
from Scraper.scrape_upcoming import scrape_upcoming_event  # noqa: E402

COMPARE = ["p_a", "slpm_a", "slpm_b", "td_a", "td_b", "ctrl_a", "ctrl_b"]
TOLERANCE = 1e-9


def timed(label, fn):
    start = time.perf_counter()
    with contextlib.redirect_stdout(io.StringIO()):  # hide the per-stage logging
        result = fn()
    seconds = time.perf_counter() - start
    print(f"  {label:<36} {seconds:7.1f}s")
    return result, seconds


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--index", type=int, default=0)
    parser.add_argument("--hybrid", action="store_true")
    args = parser.parse_args()

    print("Scraping the upcoming card ...")
    event = scrape_upcoming_event(index=args.index)
    print(f"  {event.get('headline')}  ({len(event.get('bouts') or [])} bouts)\n")

    connection = get_connection()
    try:
        print("Timing:")
        predict_card.clear_caches()
        full, t_full = timed("full (whole database)", lambda: predict_card.predict_event(
            event, connection, hybrid=args.hybrid, fast=False))
        predict_card.clear_caches()
        fast, t_fast = timed("fast (cold: loads DB + models)", lambda: predict_card.predict_event(
            event, connection, hybrid=args.hybrid, fast=True))
        _, t_warm = timed("fast (warm: cached, like the API)", lambda: predict_card.predict_event(
            event, connection, hybrid=args.hybrid, fast=True))
    finally:
        connection.close()

    print("\nComparing predictions:")
    worst = 0.0
    mismatches = []
    full_by_pair = {(r["fighter_a_name"], r["fighter_b_name"]): r for r in full}
    for rec in fast:
        key = (rec["fighter_a_name"], rec["fighter_b_name"])
        ref = full_by_pair.get(key)
        if ref is None:
            mismatches.append(f"{key}: missing from full run")
            continue
        for col in COMPARE:
            diff = abs(float(rec[col]) - float(ref[col]))
            worst = max(worst, diff)
            if diff > TOLERANCE:
                mismatches.append(f"{key[0]} vs {key[1]}  {col}: full={ref[col]:.6f} fast={rec[col]:.6f}")
    if len(fast) != len(full):
        mismatches.append(f"bout count differs: full={len(full)} fast={len(fast)}")

    if mismatches:
        print("  FAIL. The fast path changed these numbers:")
        for line in mismatches[:20]:
            print("   ", line)
        print("  Keep using fast=False and send this output to Claude.")
        return 1

    print(f"  PASS. All {len(fast)} bouts identical (largest difference {worst:.1e}).")
    print(f"\nSpeed-up: {t_full / t_fast:.1f}x cold, {t_full / t_warm:.1f}x warm")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
