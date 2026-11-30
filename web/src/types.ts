// These mirror the Pydantic models in api/schemas.py.
// If you change one side, change the other.

export interface Health {
  status: string
  mode: 'live' | 'demo' | 'hosted'
  hybrid: boolean
}

export interface EventSummary {
  index: number
  headline: string | null
  date: string | null
  location: string | null
  url: string | null
}

export type Pick = 'A' | 'B' | 'TOSSUP'

export interface BoutPrediction {
  fighter_a_name: string
  fighter_b_name: string
  fighter_a_id: number | null
  fighter_b_id: number | null
  weight_class: string | null
  scheduled_rounds: number | null
  is_main: boolean
  is_title: boolean
  p_a: number
  p_b: number
  pick: Pick
  is_high_conf: boolean
  slpm_a: number | null
  slpm_b: number | null
  td_a: number | null
  td_b: number | null
  ctrl_a: number | null // seconds
  ctrl_b: number | null
  a_missing: boolean
  b_missing: boolean
}

export interface CardPrediction {
  event: EventSummary
  bouts: BoutPrediction[]
  generated_at: string
}

export interface MatchupRequest {
  fighter_a_id: number
  fighter_b_id: number
  rounds: 3 | 5
  weight_class?: string
  as_of?: string // YYYY-MM-DD
}

export interface FighterHit {
  fighter_id: number
  fighter_name: string
}

export interface FighterBio {
  status: string | null
  place_of_birth: string | null
  trains_at: string | null
  fighting_style: string | null
  age: number | null
  height: number | null // inches
  weight: number | null // lbs
  reach: number | null // inches
  octagon_debut: string | null
}

export interface FighterStats {
  sig_strikes_landed_per_min: number | null
  sig_strikes_absorbed_per_min: number | null
  takedown_avg_per_15_min: number | null
  submission_avg_per_15_min: number | null
  sig_strikes_defense: number | null
  takedown_defense: number | null
  knockdown_avg: number | null
  average_fight_time: number | null // seconds
  standing_percent: number | null
  clinch_percent: number | null
  ground_percent: number | null
  head_percent: number | null
  body_percent: number | null
  leg_percent: number | null
  ko_percent: number | null
  dec_percent: number | null
  sub_percent: number | null
}

export interface FightRow {
  fight_id: number
  event_date: string | null
  event_headline: string | null
  opponent_id: number | null
  opponent_name: string | null
  result: string
  method: string | null
  round: number | null
  time: string | null
  weight_class: string | null
}

export interface FighterProfile {
  fighter_id: number
  fighter_name: string
  record: { wins: number; losses: number; other: number }
  bio: FighterBio
  stats: FighterStats
  recent_fights: FightRow[]
}

export interface LedgerSummary {
  n_logged: number
  n_pending: number
  n_tossup: number
  n_picks_scored: number
  n_correct: number
  n_high_scored: number
  n_high_correct: number
  n_void: number
  accuracy: number | null
  high_conf_accuracy: number | null
}

export interface LedgerPick {
  event_date: string | null
  event_headline: string | null
  fighter_a_name: string
  fighter_b_name: string
  p_a: number
  p_b: number
  pick: Pick
  is_high_conf: boolean
  winner_side: 'A' | 'B' | null
  outcome_type: string | null
  pick_correct: boolean | null
}

export interface Ledger {
  summary: LedgerSummary
  picks: LedgerPick[]
}
