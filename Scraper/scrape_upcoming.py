"""Scrape UFCStats upcoming event listings and fight cards.

Upcoming pages have no results or totals. Fighter names, profile URLs,
weight class, and event date are enough to build as-of-event dummy rows.
"""

import asyncio
from datetime import datetime
from urllib.parse import urljoin

from bs4 import BeautifulSoup
from playwright.async_api import async_playwright

UPCOMING_URL = "http://ufcstats.com/statistics/events/upcoming"


def _clean(value):
    if value is None:
        return None
    if hasattr(value, "get_text"):
        return value.get_text(" ", strip=True)
    text = str(value).strip()
    return text or None


def _norm_url(url):
    if not url:
        return None
    return str(url).strip().replace("https://", "http://").rstrip("/")


def parse_upcoming_listing(html, listing_url=UPCOMING_URL):
    soup = BeautifulSoup(html, "html.parser")
    events = []
    for row in soup.find_all("tr", class_="b-statistics__table-row"):
        anchor = row.find("a", class_="b-link b-link_style_black")
        if not anchor:
            continue
        href = anchor.get("href")
        if not href:
            continue
        headline = _clean(anchor)
        date_iso = None
        date_tag = row.find("span", class_="b-statistics__date")
        if date_tag:
            date_text = _clean(date_tag)
            if date_text:
                try:
                    date_iso = datetime.strptime(date_text, "%B %d, %Y").date().isoformat()
                except ValueError:
                    date_iso = date_text
            else:
                date_iso = None
        location_tag = row.find(
            "td",
            class_="b-statistics__table-col b-statistics__table-col_style_big-top-padding",
        )
        events.append(
            {
                "url": _norm_url(urljoin(listing_url, href)),
                "headline": headline,
                "date": date_iso,
                "location": _clean(location_tag) if location_tag else None,
            }
        )
    return events


def parse_event_page(html, event_url):
    # Same link clean-up as the results scraper: relative -> full http://ufcstats.com URLs.
    from Scraper.scrape_ufc_stats import absolutize_links, fight_link_from_row

    soup = absolutize_links(BeautifulSoup(html, "html.parser"), event_url)
    headline = _clean(soup.find("span", class_="b-content__title-highlight"))
    date_iso = None
    location = None
    for item in soup.find_all("li", class_="b-list__box-list-item"):
        text = _clean(item) or ""
        lower = text.lower()
        if lower.startswith("date:"):
            raw = text.split(":", 1)[-1].strip()
            try:
                date_iso = datetime.strptime(raw, "%B %d, %Y").date().isoformat()
            except ValueError:
                date_iso = raw or None
        elif lower.startswith("location:"):
            location = text.split(":", 1)[-1].strip() or None

    bouts = []
    rows = soup.find_all(
        "tr",
        class_="b-fight-details__table-row b-fight-details__table-row__hover js-fight-details-click",
    )
    if not rows:
        rows = soup.find_all("tr", class_="b-fight-details__table-row__hover")

    for index, row in enumerate(rows):
        name_links = [
            link
            for link in row.find_all("a", class_="b-link b-link_style_black")
            if _norm_url(link.get("href") or "") and "fighter-details" in (link.get("href") or "")
        ]
        if len(name_links) < 2:
            continue
        cells = row.find_all("td")
        weight_class = None
        if len(cells) > 6:
            weight_class = _clean(cells[6])
        fight_url = _norm_url(fight_link_from_row(row))
        bouts.append(
            {
                "fighter_a_name": _clean(name_links[0]),
                "fighter_a_url": _norm_url(name_links[0].get("href")),
                "fighter_b_name": _clean(name_links[1]),
                "fighter_b_url": _norm_url(name_links[1].get("href")),
                "weight_class_raw": weight_class,
                "is_main": index == 0,
                "fight_url": fight_url,
            }
        )

    return {
        "url": _norm_url(event_url),
        "headline": headline,
        "date": date_iso,
        "location": location,
        "bouts": bouts,
    }


async def _fetch_event(event_url=None, index=0):
    async with async_playwright() as playwright:
        browser = await playwright.chromium.launch(headless=True)
        try:
            page = await browser.new_page()
            listing_meta = None
            if event_url is None:
                await page.goto(UPCOMING_URL, wait_until="networkidle")
                await page.wait_for_selector("tr.b-statistics__table-row", timeout=20000)
                listing = parse_upcoming_listing(await page.content())
                if not listing:
                    raise RuntimeError("UFCStats upcoming listing returned no events.")
                if index < 0 or index >= len(listing):
                    raise IndexError(
                        f"Upcoming index {index} is out of range (0..{len(listing) - 1})."
                    )
                listing_meta = listing[index]
                event_url = listing_meta["url"]
            await page.goto(event_url, wait_until="networkidle")
            # Wait past UFCStats' JavaScript browser check (matters for --event-url,
            # where the listing page wasn't loaded first).
            try:
                await page.wait_for_selector("tr.b-fight-details__table-row", timeout=45000)
            except Exception:
                print(f"  event page never finished loading: {event_url}")
            event = parse_event_page(await page.content(), event_url)
            if listing_meta:
                event["headline"] = event["headline"] or listing_meta.get("headline")
                event["date"] = event["date"] or listing_meta.get("date")
                event["location"] = event["location"] or listing_meta.get("location")
            return event
        finally:
            await browser.close()


async def _fetch_listing():
    async with async_playwright() as playwright:
        browser = await playwright.chromium.launch(headless=True)
        try:
            page = await browser.new_page()
            await page.goto(UPCOMING_URL, wait_until="networkidle")
            await page.wait_for_selector("tr.b-statistics__table-row", timeout=20000)
            return parse_upcoming_listing(await page.content())
        finally:
            await browser.close()


def scrape_upcoming_event(event_url=None, index=0):
    return asyncio.run(_fetch_event(event_url=event_url, index=index))


def scrape_upcoming_listing():
    return asyncio.run(_fetch_listing())
