"""Scheduled refresh for the hosted site (GitHub Actions runs this daily).

  1. Score finished cards: scrape UFCStats results for pending picks, ingest them,
     score the ledger (same as `python Models/predict_card.py --update`).
  2. Predict the next upcoming cards, log the picks to the ledger, and save each
     finished card to the card_predictions table for the website to serve.

Run it yourself from the repo root:
  python jobs/refresh.py                 # uses your laptop database
  DATABASE_URL="postgres://..." python jobs/refresh.py   # uses the hosted database

Options:
  --cards N        how many upcoming cards to predict (default 2)
  --skip-results   only predict cards
  --skip-cards     only score results
"""

import argparse
import os
import sys
import traceback
from datetime import datetime, timezone

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from psycopg2.extras import Json  # noqa: E402

from Database.create_prediction_tables import create_prediction_tables  # noqa: E402
from Database.db import get_connection  # noqa: E402

USE_HYBRID = os.getenv("UFC_USE_HYBRID", "0").strip().lower() in ("1", "true", "yes")


def score_results():
    from Models.predict_card import update_ledger_from_ufcstats

    print("\n=== 1. Scoring finished cards ===")
    update_ledger_from_ufcstats()


def predict_cards(n_cards):
    from api.live_service import to_bout
    from api.schemas import CardPrediction, EventSummary
    from Models.card_ledger import update_ledger
    from Models.predict_card import predict_event
    from Scraper.scrape_upcoming import scrape_upcoming_event, scrape_upcoming_listing

    print(f"\n=== 2. Predicting the next {n_cards} card(s) ===")
    listing = scrape_upcoming_listing()
    if not listing:
        raise RuntimeError("UFCStats upcoming listing is empty.")

    connection = get_connection()
    saved_urls = []
    failures = 0
    try:
        create_prediction_tables(connection)
        for index in range(min(n_cards, len(listing))):
            print(f"\n--- Card {index}: {listing[index].get('headline')} ---")
            try:
                event = scrape_upcoming_event(event_url=None, index=index)
                rows = predict_event(event, connection, hybrid=USE_HYBRID)
                logged, _newly_scored, _summary = update_ledger(connection, event, rows)
                card = CardPrediction(
                    event=EventSummary(
                        index=index,
                        headline=event.get("headline"),
                        date=event.get("date"),
                        location=event.get("location"),
                        url=event.get("url"),
                    ),
                    bouts=[to_bout(rec) for rec in logged],
                    generated_at=datetime.now(timezone.utc).isoformat(timespec="seconds"),
                )
                with connection.cursor() as cursor:
                    cursor.execute(
                        """
                        INSERT INTO card_predictions
                            (event_url, list_index, headline, event_date, location, payload, generated_at)
                        VALUES (%s, %s, %s, %s, %s, %s, now())
                        ON CONFLICT (event_url) DO UPDATE SET
                            list_index = EXCLUDED.list_index,
                            headline = EXCLUDED.headline,
                            event_date = EXCLUDED.event_date,
                            location = EXCLUDED.location,
                            payload = EXCLUDED.payload,
                            generated_at = now()
                        """,
                        (
                            event.get("url"),
                            index,
                            event.get("headline"),
                            event.get("date"),
                            event.get("location"),
                            Json(card.model_dump(mode="json")),
                        ),
                    )
                connection.commit()
                saved_urls.append(event.get("url"))
                print(f"  saved {len(card.bouts)} bouts")
            except Exception:  # one bad card shouldn't stop the others
                connection.rollback()
                failures += 1
                traceback.print_exc()

        # Cards that are no longer upcoming (already happened) come off the site.
        if saved_urls:
            with connection.cursor() as cursor:
                cursor.execute(
                    "DELETE FROM card_predictions WHERE NOT (event_url = ANY(%s))",
                    (saved_urls,),
                )
                print(f"\nRemoved {cursor.rowcount} old card(s) from the site.")
            connection.commit()
    finally:
        connection.close()
    return failures


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--cards", type=int, default=2)
    parser.add_argument("--skip-results", action="store_true")
    parser.add_argument("--skip-cards", action="store_true")
    args = parser.parse_args()

    failed = False
    if not args.skip_results:
        try:
            score_results()
        except Exception:
            failed = True
            traceback.print_exc()
    if not args.skip_cards:
        try:
            failed = predict_cards(args.cards) > 0 or failed
        except Exception:
            failed = True
            traceback.print_exc()

    print("\nRefresh finished" + (" with errors." if failed else "."))
    return 1 if failed else 0


if __name__ == "__main__":
    raise SystemExit(main())
