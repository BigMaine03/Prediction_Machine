"""Dry run of the results scraper on one finished event. Writes nothing to the database.

Shows what each fight page parses to, and flags anything that would go wrong
when ingested (missing names, relative fighter URLs, no winner, no stats).

Usage (from the repo root):
  python3 Scraper/check_results_scrape.py
  python3 Scraper/check_results_scrape.py http://ufcstats.com/event-details/<id>
"""

import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from Scraper.scrape_ufc_stats import scrape_events_by_urls_sync  # noqa: E402

URL = sys.argv[1] if len(sys.argv) > 1 else "http://ufcstats.com/event-details/0a66de3a797cf73a"


def problems_for(fight):
    issues = []
    fighters = fight.get("fighters") or {}
    f1, f2 = fighters.get("fighter1") or {}, fighters.get("fighter2") or {}
    for label, f in (("fighter1", f1), ("fighter2", f2)):
        if not f.get("name"):
            issues.append(f"{label} has no name")
        url = f.get("url") or ""
        if not url.startswith("http://ufcstats.com/fighter-details/"):
            issues.append(f"{label} URL is not a full ufcstats URL: {url!r}")
        if f.get("sig_str") in (None, ""):
            issues.append(f"{label} has no strike stats")
    result = fight.get("fight_result") or {}
    if len(result) != 2:
        issues.append(f"winner/loser not found (fight_result={result})")
    elif set(result) != {f1.get("url"), f2.get("url")}:
        issues.append("fight_result URLs don't match the fighter URLs")
    if not (fight.get("general_info") or {}).get("method"):
        issues.append("no method")
    if not fight.get("totals"):
        issues.append("no totals")
    return issues


def main():
    print(f"Scraping {URL} (dry run, nothing is saved) ...")
    results = scrape_events_by_urls_sync([URL])
    if not results:
        print("FAIL: the scraper returned no event.")
        return 1
    event = next(iter(results.values()))
    fights = event.get("fights") or []
    print(f"\n{event.get('headline')}  |  {event.get('date')}  |  {len(fights)} fight page(s)\n")
    if not fights:
        print("FAIL: no fight pages found. Send this output to Claude.")
        return 1

    bad = 0
    for fight in fights:
        f = fight.get("fighters") or {}
        f1, f2 = f.get("fighter1") or {}, f.get("fighter2") or {}
        info = fight.get("general_info") or {}
        result = fight.get("fight_result") or {}
        r1, r2 = result.get(f1.get("url"), "?"), result.get(f2.get("url"), "?")
        print(f"  {f1.get('name')} ({r1})  vs  {f2.get('name')} ({r2})  |  "
              f"{info.get('method')}  R{info.get('round')} {info.get('time')}  |  "
              f"sig str {f1.get('sig_str')} / {f2.get('sig_str')}")
        issues = problems_for(fight)
        if issues:
            bad += 1
            for issue in issues:
                print(f"      ! {issue}")

    print()
    if bad:
        print(f"FAIL: {bad} of {len(fights)} fights have problems. Don't click 'Check for results' yet.")
        print("Send this whole output to Claude.")
        return 1
    print(f"PASS: all {len(fights)} fights parsed cleanly. Safe to click 'Check for results'.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
