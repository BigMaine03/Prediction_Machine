"""Response and request shapes. FastAPI uses these to validate data and build /docs.

The TypeScript types in web/src/types.ts mirror these one-to-one.
"""

from datetime import date
from typing import List, Literal, Optional

from pydantic import BaseModel, Field


class Health(BaseModel):
    status: str
    mode: Literal["live", "demo", "hosted"]
    hybrid: bool = False


class EventSummary(BaseModel):
    index: int
    headline: Optional[str] = None
    date: Optional[str] = None
    location: Optional[str] = None
    url: Optional[str] = None


class BoutPrediction(BaseModel):
    fighter_a_name: str
    fighter_b_name: str
    fighter_a_id: Optional[int] = None  # None when the fighter isn't in the database yet
    fighter_b_id: Optional[int] = None
    weight_class: Optional[str] = None
    scheduled_rounds: Optional[int] = None
    is_main: bool = False
    is_title: bool = False
    p_a: float = Field(..., description="Probability fighter A wins (0-1)")
    p_b: float
    pick: Literal["A", "B", "TOSSUP"]
    is_high_conf: bool = Field(..., description="Favorite is at 66% or higher")
    slpm_a: Optional[float] = None  # predicted significant strikes landed per minute
    slpm_b: Optional[float] = None
    td_a: Optional[float] = None  # predicted takedowns landed
    td_b: Optional[float] = None
    ctrl_a: Optional[float] = None  # predicted control time, seconds
    ctrl_b: Optional[float] = None
    a_missing: bool = False  # True = not in DB, model used debut features
    b_missing: bool = False


class CardPrediction(BaseModel):
    event: EventSummary
    bouts: List[BoutPrediction]
    generated_at: str


class MatchupRequest(BaseModel):
    fighter_a_id: int
    fighter_b_id: int
    rounds: Literal[3, 5] = 3
    weight_class: Optional[str] = None
    as_of: Optional[date] = None


class FighterHit(BaseModel):
    fighter_id: int
    fighter_name: str


class FighterBio(BaseModel):
    status: Optional[str] = None
    place_of_birth: Optional[str] = None
    trains_at: Optional[str] = None
    fighting_style: Optional[str] = None
    age: Optional[int] = None
    height: Optional[float] = None  # inches
    weight: Optional[float] = None  # lbs
    reach: Optional[float] = None  # inches
    octagon_debut: Optional[date] = None


class FighterStats(BaseModel):
    sig_strikes_landed_per_min: Optional[float] = None
    sig_strikes_absorbed_per_min: Optional[float] = None
    takedown_avg_per_15_min: Optional[float] = None
    submission_avg_per_15_min: Optional[float] = None
    sig_strikes_defense: Optional[float] = None
    takedown_defense: Optional[float] = None
    knockdown_avg: Optional[float] = None
    average_fight_time: Optional[float] = None  # seconds
    standing_percent: Optional[float] = None
    clinch_percent: Optional[float] = None
    ground_percent: Optional[float] = None
    head_percent: Optional[float] = None
    body_percent: Optional[float] = None
    leg_percent: Optional[float] = None
    ko_percent: Optional[float] = None
    dec_percent: Optional[float] = None
    sub_percent: Optional[float] = None


class FightRow(BaseModel):
    fight_id: int
    event_date: Optional[date] = None
    event_headline: Optional[str] = None
    opponent_id: Optional[int] = None
    opponent_name: Optional[str] = None
    result: str  # "win", "loss", "draw", "no_contest", ...
    method: Optional[str] = None
    round: Optional[int] = None
    time: Optional[str] = None
    weight_class: Optional[str] = None


class FighterRecord(BaseModel):
    wins: int = 0
    losses: int = 0
    other: int = 0  # draws, no contests


class FighterProfile(BaseModel):
    fighter_id: int
    fighter_name: str
    record: FighterRecord
    bio: FighterBio
    stats: FighterStats
    recent_fights: List[FightRow]


class LedgerSummary(BaseModel):
    n_logged: int
    n_pending: int
    n_tossup: int
    n_picks_scored: int
    n_correct: int
    n_high_scored: int
    n_high_correct: int
    n_void: int
    accuracy: Optional[float] = None  # n_correct / n_picks_scored
    high_conf_accuracy: Optional[float] = None


class LedgerPick(BaseModel):
    event_date: Optional[date] = None
    event_headline: Optional[str] = None
    fighter_a_name: str
    fighter_b_name: str
    p_a: float
    p_b: float
    pick: Literal["A", "B", "TOSSUP"]
    is_high_conf: bool
    winner_side: Optional[Literal["A", "B"]] = None
    outcome_type: Optional[str] = None
    pick_correct: Optional[bool] = None  # None = not scored yet (or tossup/void)


class Ledger(BaseModel):
    summary: LedgerSummary
    picks: List[LedgerPick]
