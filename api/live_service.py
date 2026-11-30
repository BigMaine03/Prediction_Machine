"""Live data: talks to PostgreSQL and runs the saved models in Models/artifacts.

The model code (Models/predict_card.py) is imported inside methods, not at the
top of the file. That keeps the API importable in demo mode, where the
database, scraper, and heavy dependencies may not be installed.
"""

import math
import threading
import time
from contextlib import contextmanager
from datetime import date, datetime
from typing import Dict, List, Optional, Tuple

from api import config
from api.schemas import (
    BoutPrediction,
    CardPrediction,
    EventSummary,
    FightRow,
    FighterBio,
    FighterHit,
    FighterProfile,
    FighterRecord,
    FighterStats,
    Ledger,
    LedgerPick,
    LedgerSummary,
    MatchupRequest,
)


class NotFound(Exception):
    pass


class ReadOnly(Exception):
    """An action the hosted (read-only) server doesn't allow."""


def _clean_float(value) -> Optional[float]:
    """numpy / NaN / None -> plain float or None (JSON can't hold NaN)."""
    if value is None:
        return None
    try:
        number = float(value)
    except (TypeError, ValueError):
        return None
    return None if math.isnan(number) else number


def _positive_id(value) -> Optional[int]:
    """predict_card gives unknown fighters negative placeholder ids; hide those."""
    try:
        number = int(value)
    except (TypeError, ValueError):
        return None
    return number if number > 0 else None


def _ratio(correct, total) -> Optional[float]:
    return (correct / total) if total else None


def to_bout(rec: dict) -> BoutPrediction:
    """Convert one dict from predict_event() into the API's BoutPrediction."""
    from Models.card_ledger import classify_pick

    pick, _tossup, high, p_a, p_b = classify_pick(rec["p_a"])
    return BoutPrediction(
        fighter_a_name=rec.get("fighter_a_name") or "Unknown",
        fighter_b_name=rec.get("fighter_b_name") or "Unknown",
        fighter_a_id=_positive_id(rec.get("fighter_a_id")),
        fighter_b_id=_positive_id(rec.get("fighter_b_id")),
        weight_class=rec.get("weight_class_norm") or rec.get("weight_class_raw"),
        scheduled_rounds=rec.get("scheduled_rounds"),
        is_main=bool(rec.get("is_main")),
        is_title=bool(rec.get("is_title")),
        p_a=p_a,
        p_b=p_b,
        pick=pick,
        is_high_conf=bool(high),
        slpm_a=_clean_float(rec.get("slpm_a")),
        slpm_b=_clean_float(rec.get("slpm_b")),
        td_a=_clean_float(rec.get("td_a")),
        td_b=_clean_float(rec.get("td_b")),
        ctrl_a=_clean_float(rec.get("ctrl_a")),
        ctrl_b=_clean_float(rec.get("ctrl_b")),
        a_missing=bool(rec.get("a_missing")),
        b_missing=bool(rec.get("b_missing")),
    )


class LiveService:
    mode = "live"

    def __init__(self):
        # Running the models on a full card takes a while, so results are cached
        # per event index. The lock stops two requests from running the same card twice.
        self._card_cache: Dict[int, Tuple[float, CardPrediction]] = {}
        self._card_lock = threading.Lock()
        self._listing_cache: Optional[Tuple[float, List[EventSummary]]] = None

    @contextmanager
    def _connection(self):
        from Database.db import get_connection

        connection = get_connection(config.DATABASE_URL)
        try:
            yield connection
        finally:
            connection.close()

    # ---- Upcoming events -------------------------------------------------

    def upcoming_events(self) -> List[EventSummary]:
        from Scraper.scrape_upcoming import scrape_upcoming_listing

        now = time.time()
        if self._listing_cache and now - self._listing_cache[0] < config.CARD_CACHE_SECONDS:
            return self._listing_cache[1]
        listing = scrape_upcoming_listing()
        events = [
            EventSummary(
                index=i,
                headline=event.get("headline"),
                date=event.get("date"),
                location=event.get("location"),
                url=event.get("url"),
            )
            for i, event in enumerate(listing)
        ]
        self._listing_cache = (now, events)
        return events

    def card_predictions(self, index: int, refresh: bool = False) -> CardPrediction:
        from Models.card_ledger import update_ledger
        from Models.predict_card import predict_event
        from Scraper.scrape_upcoming import scrape_upcoming_event

        with self._card_lock:
            cached = self._card_cache.get(index)
            if cached and not refresh and time.time() - cached[0] < config.CARD_CACHE_SECONDS:
                return cached[1]

            event = scrape_upcoming_event(event_url=None, index=index)
            with self._connection() as connection:
                rows = predict_event(event, connection, hybrid=config.USE_HYBRID)
                # Same behaviour as the CLI: every card prediction is logged to the
                # ledger so it can be scored once the fights happen.
                logged, _newly_scored, _summary = update_ledger(connection, event, rows)

            result = CardPrediction(
                event=EventSummary(
                    index=index,
                    headline=event.get("headline"),
                    date=event.get("date"),
                    location=event.get("location"),
                    url=event.get("url"),
                ),
                bouts=[to_bout(rec) for rec in logged],
                generated_at=datetime.now().isoformat(timespec="seconds"),
            )
            self._card_cache[index] = (time.time(), result)
            return result

    # ---- Head-to-head ----------------------------------------------------

    def predict_matchup(self, req: MatchupRequest) -> BoutPrediction:
        from Models.predict_card import predict_event

        with self._connection() as connection:
            with connection.cursor() as cursor:
                cursor.execute(
                    "SELECT fighter_id, fighter_name, fighter_url FROM fighters WHERE fighter_id IN (%s, %s)",
                    (req.fighter_a_id, req.fighter_b_id),
                )
                found = {row[0]: row for row in cursor.fetchall()}
            for fighter_id in (req.fighter_a_id, req.fighter_b_id):
                if fighter_id not in found:
                    raise NotFound(f"Fighter {fighter_id} not found")
            a, b = found[req.fighter_a_id], found[req.fighter_b_id]
            as_of = (req.as_of or date.today()).isoformat()
            event = {
                "headline": f"{a[1]} vs {b[1]}",
                "date": as_of,
                "location": None,
                "url": None,
                "bouts": [
                    {
                        "fighter_a_name": a[1],
                        "fighter_a_url": a[2],
                        "fighter_b_name": b[1],
                        "fighter_b_url": b[2],
                        "weight_class_raw": req.weight_class,
                        # predict_card treats the main event as 5 rounds.
                        "is_main": req.rounds == 5,
                        "fight_url": None,
                    }
                ],
            }
            # Hypothetical matchups are NOT written to the ledger.
            rows = predict_event(event, connection, hybrid=config.USE_HYBRID)
        if not rows:
            raise NotFound("Could not build a prediction for this matchup")
        bout = to_bout(rows[0])
        bout.is_main = False  # is_main was only used to get 5 rounds; don't badge it as a main event
        return bout

    # ---- Fighters --------------------------------------------------------

    def search_fighters(self, query: str, limit: int) -> List[FighterHit]:
        pattern = "%" + query.replace("\\", "\\\\").replace("%", "\\%").replace("_", "\\_") + "%"
        with self._connection() as connection:
            with connection.cursor() as cursor:
                cursor.execute(
                    """
                    SELECT fighter_id, fighter_name FROM fighters
                    WHERE fighter_name ILIKE %s
                    ORDER BY (lower(fighter_name) LIKE lower(%s)) DESC, fighter_name
                    LIMIT %s
                    """,
                    (pattern, query + "%", limit),
                )
                return [FighterHit(fighter_id=r[0], fighter_name=r[1]) for r in cursor.fetchall()]

    def fighter_profile(self, fighter_id: int) -> FighterProfile:
        bio_cols = list(FighterBio.model_fields)
        stat_cols = list(FighterStats.model_fields)
        with self._connection() as connection:
            with connection.cursor() as cursor:
                cursor.execute(
                    f"""
                    SELECT f.fighter_id, f.fighter_name, {", ".join("b." + c for c in bio_cols)}
                    FROM fighters f LEFT JOIN fighter_bio b ON b.fighter_id = f.fighter_id
                    WHERE f.fighter_id = %s
                    """,
                    (fighter_id,),
                )
                row = cursor.fetchone()
                if row is None:
                    raise NotFound(f"Fighter {fighter_id} not found")
                name = row[1]
                bio = FighterBio(**dict(zip(bio_cols, row[2:])))

                cursor.execute(
                    f"SELECT {', '.join(stat_cols)} FROM fighter_performance_stats WHERE fighter_id = %s",
                    (fighter_id,),
                )
                stat_row = cursor.fetchone()
                stats = FighterStats(**dict(zip(stat_cols, stat_row))) if stat_row else FighterStats()

                cursor.execute(
                    """
                    SELECT
                        COUNT(*) FILTER (WHERE winner_id = %(id)s),
                        COUNT(*) FILTER (WHERE winner_id IS NOT NULL AND winner_id <> %(id)s),
                        COUNT(*) FILTER (WHERE winner_id IS NULL)
                    FROM fights
                    WHERE %(id)s IN (fighter1_id, fighter2_id)
                    """,
                    {"id": fighter_id},
                )
                wins, losses, other = cursor.fetchone()

                cursor.execute(
                    """
                    SELECT
                        fi.fight_id, e.event_date, e.headline,
                        o.fighter_id, o.fighter_name,
                        CASE
                            WHEN fi.winner_id = %(id)s THEN 'win'
                            WHEN fi.winner_id IS NOT NULL THEN 'loss'
                            ELSE COALESCE(fi.outcome_type, 'unknown')
                        END,
                        fi.method, fi.round, fi.time, fi.weight_class
                    FROM fights fi
                    JOIN events e ON e.event_id = fi.event_id
                    LEFT JOIN fighters o ON o.fighter_id =
                        CASE WHEN fi.fighter1_id = %(id)s THEN fi.fighter2_id ELSE fi.fighter1_id END
                    WHERE %(id)s IN (fi.fighter1_id, fi.fighter2_id)
                    ORDER BY e.event_date DESC NULLS LAST, fi.fight_id DESC
                    LIMIT 15
                    """,
                    {"id": fighter_id},
                )
                fight_cols = list(FightRow.model_fields)
                fights = [FightRow(**dict(zip(fight_cols, r))) for r in cursor.fetchall()]

        return FighterProfile(
            fighter_id=fighter_id,
            fighter_name=name,
            record=FighterRecord(wins=wins, losses=losses, other=other),
            bio=bio,
            stats=stats,
            recent_fights=fights,
        )

    # ---- Track record ----------------------------------------------------

    def update_results(self, limit: int) -> Ledger:
        """Same as `predict_card.py --update`: scrape finished cards that have
        pending picks, ingest the results, score the picks, then return the ledger."""
        from Models.predict_card import clear_caches, update_ledger_from_ufcstats

        with self._card_lock:  # don't scrape while a card prediction is running
            update_ledger_from_ufcstats()
            # New fights are in the database now: drop the cached fight history
            # and the cached card predictions so the next request uses them.
            clear_caches()
            self._card_cache.clear()
        return self.ledger(limit)

    def ledger(self, limit: int) -> Ledger:
        from Models.card_ledger import ledger_summary, score_pending_picks

        with self._connection() as connection:
            score_pending_picks(connection)  # pick up results of fights that have happened
            raw = ledger_summary(connection)
            with connection.cursor() as cursor:
                cursor.execute(
                    """
                    SELECT event_date, event_headline, fighter_a_name, fighter_b_name,
                           p_a, p_b, pick, is_high_conf_66, winner_side, outcome_type, pick_correct
                    FROM card_picks
                    ORDER BY event_date DESC NULLS LAST, card_pick_id
                    LIMIT %s
                    """,
                    (limit,),
                )
                pick_cols = list(LedgerPick.model_fields)
                picks = [LedgerPick(**dict(zip(pick_cols, r))) for r in cursor.fetchall()]

        summary = LedgerSummary(
            **{k: int(raw.get(k) or 0) for k in LedgerSummary.model_fields if k.startswith("n_")},
            accuracy=_ratio(raw["n_correct"], raw["n_picks_scored"]),
            high_conf_accuracy=_ratio(raw["n_high_correct"], raw["n_high_scored"]),
        )
        return Ledger(summary=summary, picks=picks)


class HostedService(LiveService):
    """Hosted server: serves the cards that jobs/refresh.py stored, instead of
    scraping UFCStats and running every model on each visit. Head to Head,
    fighters and the ledger work exactly like LiveService."""

    mode = "hosted"

    def upcoming_events(self) -> List[EventSummary]:
        with self._connection() as connection:
            with connection.cursor() as cursor:
                cursor.execute(
                    """
                    SELECT list_index, headline, event_date, location, event_url
                    FROM card_predictions ORDER BY list_index
                    """
                )
                return [
                    EventSummary(index=r[0], headline=r[1], date=r[2], location=r[3], url=r[4])
                    for r in cursor.fetchall()
                ]

    def card_predictions(self, index: int, refresh: bool = False) -> CardPrediction:
        with self._connection() as connection:
            with connection.cursor() as cursor:
                cursor.execute(
                    "SELECT payload FROM card_predictions WHERE list_index = %s "
                    "ORDER BY generated_at DESC LIMIT 1",
                    (index,),
                )
                row = cursor.fetchone()
        if row is None:
            raise NotFound(
                "No predictions stored for this card yet. They're added by the daily refresh job."
            )
        return CardPrediction(**row[0])

    def update_results(self, limit: int) -> Ledger:
        raise ReadOnly("Results are checked automatically every day on the hosted site.")
