"""Deterministic precision layer on top of the win model.

These caps do not retrain the tree. They shrink P(win) toward 0.5 when
domain knowledge says the model should not be high-confidence: debuts,
thin UFC history, both corners unassigned to a style, or both missing
core as-of-T stats. NC/draw are already unlabeled in training (y_a_win
NULL) and are scored as non-wins in the ledger.
"""

import numpy as np
import pandas as pd


THIN_FIGHTS = 5
CAP_THIN = 0.62
CAP_UNASSIGNED = 0.60
CAP_MISSING_CORE = 0.60


def _as_bool(value):
    if value is None or (isinstance(value, float) and np.isnan(value)):
        return False
    if isinstance(value, (bool, np.bool_)):
        return bool(value)
    return str(value).strip().lower() in ("true", "1", "t", "yes")


def _as_float(value, default=np.nan):
    if value is None:
        return default
    try:
        number = float(value)
    except (TypeError, ValueError):
        return default
    if np.isnan(number):
        return default
    return number


def _is_thin(row):
    a_n = _as_float(row.get("a_career_fights_count"), 0.0)
    b_n = _as_float(row.get("b_career_fights_count"), 0.0)
    a_debut = _as_bool(row.get("a_debut_flag"))
    b_debut = _as_bool(row.get("b_debut_flag"))
    return a_debut or b_debut or a_n < THIN_FIGHTS or b_n < THIN_FIGHTS


def _has(row, key):
    if hasattr(row, "index"):
        return key in row.index
    return key in row


def _both_unassigned(row):
    if not _has(row, "a_style_assigned") or not _has(row, "b_style_assigned"):
        return False
    a = _as_float(row.get("a_style_assigned"), 0.0)
    b = _as_float(row.get("b_style_assigned"), 0.0)
    return a < 0.5 and b < 0.5


def _core_missing(row):
    def missing(side):
        slpm = row.get(f"{side}_career_sig_str_landed_pm_avg")
        tdd = row.get(f"{side}_career_td_defense_avg")
        return pd.isna(slpm) and pd.isna(tdd)

    return missing("a") and missing("b")


def apply_hybrid_rules(p_a, row):
    """Clip |p-0.5| when the fight is too thin to support high confidence.

    Returns (p_adjusted, flags). The pick side is unchanged unless the
    raw probability was exactly 0.5 after rounding.
    """
    p = float(np.clip(_as_float(p_a, 0.5), 1e-6, 1.0 - 1e-6))
    flags = []
    cap = 1.0
    if _both_unassigned(row) or _core_missing(row):
        cap = min(cap, CAP_UNASSIGNED)
        flags.append("cap_unassigned" if _both_unassigned(row) else "cap_missing_core")
    elif _is_thin(row):
        cap = min(cap, CAP_THIN)
        flags.append("cap_thin")
    if cap < 1.0:
        p = float(np.clip(p, 1.0 - cap, cap))
    return p, flags


def apply_rules_to_probs(frame, probs):
    """Vector of adjusted P(A wins) aligned to frame rows."""
    probs = np.asarray(probs, dtype=float)
    if len(probs) != len(frame):
        raise ValueError(f"rule probs length {len(probs)} != rows {len(frame)}")
    adjusted = np.empty(len(probs), dtype=float)
    flag_lists = []
    for i, (_, row) in enumerate(frame.iterrows()):
        adjusted[i], flags = apply_hybrid_rules(probs[i], row)
        flag_lists.append(flags)
    return adjusted, flag_lists
