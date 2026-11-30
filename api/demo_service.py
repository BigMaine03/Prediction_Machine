"""Demo data: same interface as LiveService, but no database or models needed.

Every fighter, event, and number here is made up. Use it to work on the
front end without Postgres running, or to deploy a public demo.
"""

import hashlib
from datetime import date, datetime, timedelta
from typing import List

from api.live_service import NotFound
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

FIGHTERS = {
    1: ("Marco Valdez", "Lightweight", "Striker"),
    2: ("Dmitri Orlov", "Lightweight", "Wrestler"),
    3: ("Kenji Arata", "Featherweight", "Striker"),
    4: ("Luis Pereira", "Featherweight", "BJJ"),
    5: ("Tom Okafor", "Middleweight", "Boxer"),
    6: ("Sam Brennan", "Middleweight", "Wrestler"),
    7: ("Ana Costa", "Women's Strawweight", "Muay Thai"),
    8: ("Mia Lindqvist", "Women's Strawweight", "Grappler"),
    9: ("Rafael Duarte", "Welterweight", "Kickboxer"),
    10: ("Jake Holloway", "Welterweight", "Wrestler"),
    11: ("Omar Haddad", "Bantamweight", "Striker"),
    12: ("Chris Tanaka", "Bantamweight", "Grappler"),
}

# (fighter A id, fighter B id, p_a, rounds, is_main, is_title)
DEMO_CARD = [
    (1, 2, 0.612, 5, True, True),
    (9, 10, 0.548, 3, False, False),
    (3, 4, 0.703, 3, False, False),
    (7, 8, 0.500, 3, False, False),
    (5, 6, 0.381, 3, False, False),
    (11, 12, 0.455, 3, False, False),
]


def _seed(*parts) -> float:
    """Stable pseudo-random number in [0, 1) so demo data never changes between requests."""
    digest = hashlib.md5("|".join(map(str, parts)).encode()).hexdigest()
    return int(digest[:8], 16) / 0xFFFFFFFF


def _classify(p_a: float):
    pct_a, pct_b = round(p_a * 100, 1), round((1 - p_a) * 100, 1)
    if pct_a == 50.0:
        return "TOSSUP", False
    return ("A" if pct_a > 50 else "B"), max(pct_a, pct_b) >= 66.0


def _bout(a_id, b_id, p_a, rounds, is_main=False, is_title=False) -> BoutPrediction:
    pick, high = _classify(p_a)
    a_name, weight_class, a_style = FIGHTERS[a_id]
    b_name, _, b_style = FIGHTERS[b_id]

    def stat(fid, style, key, lo, hi, grappler_bonus=0.0):
        boost = grappler_bonus if style in ("Wrestler", "Grappler", "BJJ") else 0.0
        return round(lo + (hi - lo) * _seed(fid, key) + boost, 2)

    return BoutPrediction(
        fighter_a_name=a_name,
        fighter_b_name=b_name,
        fighter_a_id=a_id,
        fighter_b_id=b_id,
        weight_class=weight_class + (" Title" if is_title else ""),
        scheduled_rounds=rounds,
        is_main=is_main,
        is_title=is_title,
        p_a=p_a,
        p_b=round(1 - p_a, 4),
        pick=pick,
        is_high_conf=high,
        slpm_a=stat(a_id, a_style, "slpm", 2.5, 6.0),
        slpm_b=stat(b_id, b_style, "slpm", 2.5, 6.0),
        td_a=stat(a_id, a_style, "td", 0.0, 1.0, 1.4),
        td_b=stat(b_id, b_style, "td", 0.0, 1.0, 1.4),
        ctrl_a=stat(a_id, a_style, "ctrl", 20, 120, 150) * (rounds / 3),
        ctrl_b=stat(b_id, b_style, "ctrl", 20, 120, 150) * (rounds / 3),
    )


class DemoService:
    mode = "demo"

    def upcoming_events(self) -> List[EventSummary]:
        soon = date.today() + timedelta(days=(5 - date.today().weekday()) % 7 or 7)
        return [
            EventSummary(index=0, headline="Demo Fight Night: Valdez vs. Orlov",
                         date=soon.strftime("%B %d, %Y"), location="Las Vegas, Nevada, USA"),
            EventSummary(index=1, headline="Demo Fight Night: Arata vs. Pereira",
                         date=(soon + timedelta(days=7)).strftime("%B %d, %Y"), location="Detroit, Michigan, USA"),
        ]

    def card_predictions(self, index: int, refresh: bool = False) -> CardPrediction:
        events = self.upcoming_events()
        if not 0 <= index < len(events):
            raise NotFound(f"No upcoming event at index {index}")
        card = DEMO_CARD if index == 0 else [DEMO_CARD[2], DEMO_CARD[0], DEMO_CARD[4]]
        bouts = []
        for i, (a, b, p, rounds, main, title) in enumerate(card):
            is_main = i == 0
            bouts.append(_bout(a, b, p, 5 if is_main else 3, is_main, title and is_main))
        return CardPrediction(event=events[index], bouts=bouts,
                              generated_at=datetime.now().isoformat(timespec="seconds"))

    def predict_matchup(self, req: MatchupRequest) -> BoutPrediction:
        for fid in (req.fighter_a_id, req.fighter_b_id):
            if fid not in FIGHTERS:
                raise NotFound(f"Fighter {fid} not found")
        p_a = round(0.3 + 0.4 * _seed(min(req.fighter_a_id, req.fighter_b_id), max(req.fighter_a_id, req.fighter_b_id)), 3)
        if req.fighter_a_id > req.fighter_b_id:
            p_a = round(1 - p_a, 3)  # keep the answer symmetric when you swap corners
        return _bout(req.fighter_a_id, req.fighter_b_id, p_a, req.rounds)

    def search_fighters(self, query: str, limit: int) -> List[FighterHit]:
        q = query.lower()
        hits = [FighterHit(fighter_id=i, fighter_name=n) for i, (n, _, _) in FIGHTERS.items() if q in n.lower()]
        hits.sort(key=lambda h: (not h.fighter_name.lower().startswith(q), h.fighter_name))
        return hits[:limit]

    def fighter_profile(self, fighter_id: int) -> FighterProfile:
        if fighter_id not in FIGHTERS:
            raise NotFound(f"Fighter {fighter_id} not found")
        name, weight_class, style = FIGHTERS[fighter_id]
        s = lambda key: _seed(fighter_id, key)  # noqa: E731
        fights = []
        others = [k for k in FIGHTERS if k != fighter_id]
        for n in range(8):
            opp = others[int(s(f"opp{n}") * len(others))]
            won = s(f"res{n}") < 0.68
            method = ["KO/TKO", "Submission", "Decision - Unanimous", "Decision - Split"][int(s(f"m{n}") * 4)]
            fights.append(FightRow(
                fight_id=fighter_id * 100 + n,
                event_date=date.today() - timedelta(days=120 * (n + 1)),
                event_headline=f"Demo Fight Night {40 - n}",
                opponent_id=opp, opponent_name=FIGHTERS[opp][0],
                result="win" if won else "loss", method=method,
                round=3 if method.startswith("Decision") else 1 + int(s(f"r{n}") * 3),
                time="5:00" if method.startswith("Decision") else f"{1 + int(s(f't{n}') * 4)}:{int(s(f's{n}') * 60):02d}",
                weight_class=weight_class,
            ))
        wins = sum(f.result == "win" for f in fights) + 6
        return FighterProfile(
            fighter_id=fighter_id,
            fighter_name=name,
            record=FighterRecord(wins=wins, losses=len(fights) - (wins - 6) + 1, other=0),
            bio=FighterBio(status="Active", fighting_style=style, age=24 + int(s("age") * 12),
                           height=66 + int(s("h") * 9), weight=None, reach=68 + int(s("rch") * 10),
                           place_of_birth="Demo City", trains_at="Demo MMA Academy",
                           octagon_debut=date(2018 + int(s("deb") * 6), 3, 1)),
            stats=FighterStats(
                sig_strikes_landed_per_min=round(2.5 + 3.5 * s("slpm"), 2),
                sig_strikes_absorbed_per_min=round(2.0 + 3.0 * s("sapm"), 2),
                takedown_avg_per_15_min=round(4.0 * s("tdavg"), 2),
                submission_avg_per_15_min=round(1.5 * s("subavg"), 2),
                sig_strikes_defense=round(0.45 + 0.2 * s("strdef"), 2),
                takedown_defense=round(0.4 + 0.5 * s("tddef"), 2),
                knockdown_avg=round(0.8 * s("kd"), 2),
                average_fight_time=round(400 + 500 * s("aft")),
                standing_percent=0.7, clinch_percent=0.15, ground_percent=0.15,
                head_percent=0.6, body_percent=0.2, leg_percent=0.2,
                ko_percent=0.4, dec_percent=0.4, sub_percent=0.2,
            ),
            recent_fights=fights,
        )

    def update_results(self, limit: int) -> Ledger:
        return self.ledger(limit)

    def ledger(self, limit: int) -> Ledger:
        picks = []
        for n in range(24):
            a, b = 1 + (n * 5) % 12, 1 + (n * 7 + 3) % 12
            if a == b:
                b = 1 + b % 12
            p_a = round(0.3 + 0.45 * _seed("ledger", n), 3)
            pick, high = _classify(p_a)
            scored = n >= 4
            favorite_won = _seed("won", n) < (0.55 + (0.12 if high else 0))
            winner = None
            if scored and pick != "TOSSUP":
                winner = pick if favorite_won else ("B" if pick == "A" else "A")
            picks.append(LedgerPick(
                event_date=date.today() - timedelta(days=7 * (n // 4)),
                event_headline=f"Demo Fight Night {40 - n // 4}",
                fighter_a_name=FIGHTERS[a][0], fighter_b_name=FIGHTERS[b][0],
                p_a=p_a, p_b=round(1 - p_a, 3), pick=pick, is_high_conf=high,
                winner_side=winner, outcome_type=("win" if winner else None),
                pick_correct=(winner == pick) if winner else None,
            ))
        scored = [p for p in picks if p.pick_correct is not None]
        high = [p for p in scored if p.is_high_conf]
        correct = sum(p.pick_correct for p in scored)
        high_correct = sum(p.pick_correct for p in high)
        summary = LedgerSummary(
            n_logged=len(picks), n_pending=sum(p.winner_side is None for p in picks),
            n_tossup=sum(p.pick == "TOSSUP" for p in picks),
            n_picks_scored=len(scored), n_correct=correct,
            n_high_scored=len(high), n_high_correct=high_correct, n_void=0,
            accuracy=correct / len(scored) if scored else None,
            high_conf_accuracy=high_correct / len(high) if high else None,
        )
        return Ledger(summary=summary, picks=picks[:limit])
