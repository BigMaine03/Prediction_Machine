"""Diagnose why the results scraper finds 0 fights on UFCStats event pages.

Opens one completed event page twice, first with a hidden (headless) browser
like the scraper uses, then with a visible browser window, and reports what
each one sees every 5 seconds. Saves a screenshot and the HTML for each.

Usage (from the repo root):
  python3 Scraper/debug_event_page.py
  python3 Scraper/debug_event_page.py http://ufcstats.com/event-details/<id>
"""

import asyncio
import sys

from playwright.async_api import async_playwright

URL = sys.argv[1] if len(sys.argv) > 1 else "http://ufcstats.com/event-details/0a66de3a797cf73a"
FIGHT_ROWS = "tr.b-fight-details__table-row[data-link]"


async def check(headless):
    mode = "hidden" if headless else "visible"
    print(f"\n--- {mode} browser ---")
    async with async_playwright() as playwright:
        browser = await playwright.chromium.launch(headless=headless)
        try:
            page = await browser.new_page()
            await page.goto(URL, wait_until="networkidle")
            rows = 0
            for second in range(0, 35, 5):
                title = await page.title()
                rows = await page.locator(FIGHT_ROWS).count()
                all_rows = await page.locator("tr").count()
                print(f"  after {second:>2}s: title={title!r}  fight rows={rows}  all table rows={all_rows}")
                if rows:
                    break
                await page.wait_for_timeout(5000)
            await page.screenshot(path=f"debug_event_{mode}.png", full_page=True)
            with open(f"debug_event_{mode}.html", "w", encoding="utf-8") as fh:
                fh.write(await page.content())
            print(f"  saved debug_event_{mode}.png and debug_event_{mode}.html")
            return rows
        finally:
            await browser.close()


async def main():
    print(f"Event page: {URL}")
    hidden = await check(headless=True)
    visible = await check(headless=False)
    print("\nResult:")
    if hidden:
        print("  Hidden browser sees the fights. The scraper should work. Send Claude the full update output.")
    elif visible:
        print("  Only the visible browser gets past UFCStats' check. Send this output to Claude.")
    else:
        print("  Neither browser sees fights. Send this output and debug_event_visible.png to Claude.")


if __name__ == "__main__":
    asyncio.run(main())
