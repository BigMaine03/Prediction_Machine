"""Train the hybrid win model: style clusters + stacked XGB + rule caps.

Does not overwrite Models/artifacts/{win,slpm,td,ctrl}.joblib.

SLpM/TD stay the saved production models. FIT stack columns are walk-forward
OOF (cached after the first run). KMeans is fit on FIT page corners only.
k is chosen on VAL page logloss; TEST is quoted once after that freeze.

Usage
-----
  python Models/train_hybrid.py
  python Models/train_hybrid.py --ks 4,5,6,8
"""

import argparse
import csv
import os
import sys

import joblib
import numpy as np
import pandas as pd
from sklearn.metrics import accuracy_score, brier_score_loss, log_loss

sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..")))

from Database.db import get_connection
from Models.hybrid_rules import apply_rules_to_probs
from Models.style_clusters import (
    StyleClusterer,
    attach_style_clusters,
    print_cluster_profile,
    style_feature_columns,
)
from Models.train_baseline import (
    ARTIFACT_DIR,
    STACK_FEATURE_COLS,
    apply_stack_columns,
    feature_columns,
    fit_classifier,
    load_artifact,
    load_train_table,
    page_only,
    print_era,
    production_stat_preds,
    sample_weights,
    save_artifacts,
    time_slices,
    to_numeric_features,
    walk_forward_oof_preds,
    _best_trees,
)


HYBRID_DIR = os.path.join(ARTIFACT_DIR, "hybrid")
OOF_CACHE = os.path.join(ARTIFACT_DIR, "oof_stack_cache.joblib")
SWEEP_CSV = os.path.join(HYBRID_DIR, "k_sweep.csv")
HIGH_CONF = 0.66
CONF_GAP = 0.10
DEFAULT_KS = (4, 5, 6, 8)


def parse_args(argv=None):
    parser = argparse.ArgumentParser(description="Train hybrid style-cluster win model.")
    parser.add_argument(
        "--ks",
        default=",".join(str(k) for k in DEFAULT_KS),
        help="Comma-separated k values to try (default 4,5,6,8)",
    )
    return parser.parse_args(argv)


def _oof_key(fit, win_cols, grappling_cols):
    dates = pd.to_datetime(fit["event_date"])
    fights = pd.to_numeric(fit["fight_id"], errors="coerce")
    return {
        "n_fit": int(len(fit)),
        "date_min": str(dates.min()),
        "date_max": str(dates.max()),
        "n_win_cols": int(len(win_cols)),
        "n_grappling_cols": int(len(grappling_cols)),
        "fight_head": [int(x) for x in fights.head(5).fillna(-1).tolist()],
        "fight_tail": [int(x) for x in fights.tail(5).fillna(-1).tolist()],
    }


def load_or_compute_oof(fit, win_cols, grappling_cols):
    key = _oof_key(fit, win_cols, grappling_cols)
    if os.path.exists(OOF_CACHE):
        blob = joblib.load(OOF_CACHE)
        if blob.get("key") == key and len(blob.get("oof_slpm", [])) == len(fit):
            print("Using cached FIT OOF SLpM/TD stack.")
            return np.asarray(blob["oof_slpm"], dtype=float), np.asarray(
                blob["oof_td"], dtype=float
            )
    print("Walk-forward OOF stacks on FIT (SLpM + TD) ...")
    oof_slpm = walk_forward_oof_preds(fit, win_cols, "y_a_sig_str_landed_pm", "SLpM")
    oof_td = walk_forward_oof_preds(fit, grappling_cols, "y_a_td_landed", "TD")
    joblib.dump({"key": key, "oof_slpm": oof_slpm, "oof_td": oof_td}, OOF_CACHE)
    print(f"  cached OOF stack → {OOF_CACHE}")
    return oof_slpm, oof_td


def build_stacked_frames(fit, val, test, win_cols, grappling_cols):
    print("Loading saved SLpM / TD models ...")
    slpm = load_artifact("slpm")
    td = load_artifact("td")
    oof_slpm, oof_td = load_or_compute_oof(fit, win_cols, grappling_cols)
    fit_s = apply_stack_columns(fit, {"slpm": oof_slpm, "td": oof_td})
    val_s = apply_stack_columns(
        val,
        {
            "slpm": production_stat_preds(slpm, val),
            "td": production_stat_preds(td, val),
        },
    )
    test_s = apply_stack_columns(
        test,
        {
            "slpm": production_stat_preds(slpm, test),
            "td": production_stat_preds(td, test),
        },
    )
    return fit_s, val_s, test_s


def score_page(model, frame, x_cols, cat_maps, probs=None):
    page = page_only(frame[frame["y_a_win"].notna()])
    y = page["y_a_win"].astype(int).to_numpy()
    if probs is None:
        x, _ = to_numeric_features(page, x_cols, cat_maps=cat_maps)
        p = np.clip(model.predict_proba(x)[:, 1], 1e-6, 1.0 - 1e-6)
    else:
        p = np.clip(np.asarray(probs, dtype=float), 1e-6, 1.0 - 1e-6)
        if len(p) != len(y):
            raise ValueError(f"score probs {len(p)} != page rows {len(y)}")
    hat = (p >= 0.5).astype(int)
    metrics = {
        "n": int(len(y)),
        "logloss": float(log_loss(y, p)),
        "acc": float(accuracy_score(y, hat)),
        "brier": float(brier_score_loss(y, p)),
    }
    mask_conf = np.abs(p - 0.5) >= CONF_GAP
    metrics["n_conf"] = int(mask_conf.sum())
    metrics["acc_conf"] = (
        float(accuracy_score(y[mask_conf], hat[mask_conf]))
        if metrics["n_conf"] >= 20
        else float("nan")
    )
    mask_high = (p >= HIGH_CONF) | (p <= 1.0 - HIGH_CONF)
    metrics["n_66"] = int(mask_high.sum())
    metrics["acc_66"] = (
        float(accuracy_score(y[mask_high], hat[mask_high]))
        if metrics["n_66"] >= 10
        else float("nan")
    )
    return metrics, page, p


def train_win(fit, val, x_cols):
    y_col = "y_a_win"
    fit_w = fit[fit[y_col].notna()]
    val_w = val[val[y_col].notna()]
    x_fit, cat_maps = to_numeric_features(fit_w, x_cols)
    x_val, _ = to_numeric_features(val_w, x_cols, cat_maps=cat_maps)
    model = fit_classifier(
        x_fit,
        fit_w[y_col].astype(int),
        sample_weights(fit_w),
        x_val,
        val_w[y_col].astype(int),
    )
    return model, cat_maps, _best_trees(model)


def _fmt(value, digits=4):
    if value is None or (isinstance(value, float) and not np.isfinite(value)):
        return "   n/a"
    return f"{value:.{digits}f}"


def print_sweep_table(rows):
    header = (
        f"{'recipe':<22} {'n':>5} {'trees':>5}  "
        f"{'val_ll':>7} {'val_acc':>7} {'val@10':>7} {'val66':>7}  "
        f"{'d_val_ll':>8}"
    )
    print(header)
    print("-" * len(header))
    base_ll = rows[0]["val"]["logloss"] if rows else None
    for row in rows:
        val = row["val"]
        delta = ""
        if base_ll is not None:
            delta = f"{val['logloss'] - base_ll:+.4f}"
        print(
            f"{row['name']:<22} {row['n_features']:5d} {str(row['trees'] or '-'):>5}  "
            f"{_fmt(val['logloss'])} {_fmt(val['acc'], 3)} "
            f"{_fmt(val['acc_conf'], 3)} {_fmt(val['acc_66'], 3)}  "
            f"{delta:>8}"
        )


def write_sweep_csv(rows, path):
    os.makedirs(os.path.dirname(path), exist_ok=True)
    fieldnames = [
        "recipe",
        "k",
        "n_features",
        "trees",
        "val_n",
        "val_logloss",
        "val_acc",
        "val_n_conf",
        "val_acc_conf",
        "val_n_66",
        "val_acc_66",
        "test_n",
        "test_logloss",
        "test_acc",
        "test_n_conf",
        "test_acc_conf",
        "test_n_66",
        "test_acc_66",
        "delta_val_logloss",
        "frozen",
    ]
    base_ll = rows[0]["val"]["logloss"] if rows else None
    with open(path, "w", newline="", encoding="utf-8") as handle:
        writer = csv.DictWriter(handle, fieldnames=fieldnames)
        writer.writeheader()
        for row in rows:
            val, test = row["val"], row["test"]
            writer.writerow(
                {
                    "recipe": row["name"],
                    "k": row["k"],
                    "n_features": row["n_features"],
                    "trees": row["trees"],
                    "val_n": val["n"],
                    "val_logloss": val["logloss"],
                    "val_acc": val["acc"],
                    "val_n_conf": val["n_conf"],
                    "val_acc_conf": val["acc_conf"],
                    "val_n_66": val["n_66"],
                    "val_acc_66": val["acc_66"],
                    "test_n": test["n"],
                    "test_logloss": test["logloss"],
                    "test_acc": test["acc"],
                    "test_n_conf": test["n_conf"],
                    "test_acc_conf": test["acc_conf"],
                    "test_n_66": test["n_66"],
                    "test_acc_66": test["acc_66"],
                    "delta_val_logloss": (
                        None if base_ll is None else val["logloss"] - base_ll
                    ),
                    "frozen": int(bool(row.get("frozen"))),
                }
            )


def run_recipe(name, k, x_cols, fit, val, test, clusterer=None):
    print(f"\n--- {name}  ({len(x_cols)} cols) ---")
    model, cat_maps, trees = train_win(fit, val, x_cols)
    val_m, _, _ = score_page(model, val, x_cols, cat_maps)
    test_m, _, _ = score_page(model, test, x_cols, cat_maps)
    print(
        f"  VAL  ll={val_m['logloss']:.4f} acc={val_m['acc']:.3f}  "
        f"|p-0.5|>={CONF_GAP:g} n={val_m['n_conf']} acc={_fmt(val_m['acc_conf'], 3)}  "
        f"66%+ n={val_m['n_66']} acc={_fmt(val_m['acc_66'], 3)}  trees={trees}"
    )
    return {
        "name": name,
        "k": k,
        "n_features": len(x_cols),
        "trees": trees,
        "val": val_m,
        "test": test_m,
        "model": model,
        "cat_maps": cat_maps,
        "x_cols": list(x_cols),
        "clusterer": clusterer,
        "val_frame": val,
        "test_frame": test,
    }


def score_rules(model, frame, x_cols, cat_maps):
    raw_m, page, p_raw = score_page(model, frame, x_cols, cat_maps)
    p_adj, _ = apply_rules_to_probs(page, p_raw)
    adj_m, _, _ = score_page(model, frame, x_cols, cat_maps, probs=p_adj)
    return raw_m, adj_m


def run(argv=None):
    args = parse_args(argv)
    ks = []
    for token in str(args.ks).split(","):
        token = token.strip()
        if token:
            ks.append(int(token))
    ks = [k for k in ks if k >= 2]
    if not ks:
        raise SystemExit("Pass at least one k >= 2, e.g. --ks 4,5,6,8")

    connection = get_connection()
    try:
        print("Loading fight_model_train ...")
        df = load_train_table(connection)
    finally:
        connection.close()

    df["event_date"] = pd.to_datetime(df["event_date"])
    win_cols = feature_columns(df, recipe="win")
    grappling_cols = feature_columns(df, recipe="all")
    fit, val, test = time_slices(df)
    print_era(df, fit, val, test)
    print(
        "Hybrid: KMeans on FIT as-of-T career style stats → extra win columns. "
        "k frozen on VAL page logloss. TEST quoted after freeze."
    )
    print()

    fit_s, val_s, test_s = build_stacked_frames(fit, val, test, win_cols, grappling_cols)
    win_cols_stacked = list(win_cols) + [
        col for col in STACK_FEATURE_COLS if col not in win_cols
    ]

    rows = []
    baseline = run_recipe(
        "baseline_no_cluster",
        0,
        win_cols_stacked,
        fit_s,
        val_s,
        test_s,
        clusterer=None,
    )
    rows.append(baseline)

    for k in ks:
        clusterer = StyleClusterer(n_clusters=k).fit(fit_s)
        print()
        print_cluster_profile(clusterer)
        fit_c = attach_style_clusters(fit_s, clusterer)
        val_c = attach_style_clusters(val_s, clusterer)
        test_c = attach_style_clusters(test_s, clusterer)
        extra = style_feature_columns(fit_c)
        x_cols = list(win_cols_stacked) + [col for col in extra if col not in win_cols_stacked]
        assigned_a = float(fit_c.loc[fit_c["orientation"] == "page", "a_style_assigned"].mean())
        print(
            f"  FIT page slot-A assigned: {100.0 * assigned_a:.1f}%  "
            f"+{len(extra)} style columns"
        )
        rows.append(
            run_recipe(f"kmeans_k{k}", k, x_cols, fit_c, val_c, test_c, clusterer=clusterer)
        )

    print()
    print("VAL ranking (TEST stored in csv, not used to pick k)")
    print_sweep_table(rows)

    frozen = min(rows, key=lambda row: row["val"]["logloss"])
    for row in rows:
        row["frozen"] = row is frozen
    os.makedirs(HYBRID_DIR, exist_ok=True)
    write_sweep_csv(rows, SWEEP_CSV)
    print(f"\nWrote {SWEEP_CSV}")

    print()
    print("=" * 72)
    print(
        f"FROZEN on VAL logloss: {frozen['name']}  "
        f"val_ll={frozen['val']['logloss']:.4f}  "
        f"val_acc={frozen['val']['acc']:.4f}"
    )
    print(
        f"TEST (quoted once):    n={frozen['test']['n']}  "
        f"ll={frozen['test']['logloss']:.4f}  "
        f"acc={frozen['test']['acc']:.4f}  "
        f"66%+ n={frozen['test']['n_66']} acc={_fmt(frozen['test']['acc_66'], 3)}"
    )
    print(
        f"Baseline TEST:         n={baseline['test']['n']}  "
        f"ll={baseline['test']['logloss']:.4f}  "
        f"acc={baseline['test']['acc']:.4f}"
    )
    print("=" * 72)

    if frozen["k"] > 0:
        raw_val, rule_val = score_rules(
            frozen["model"], frozen["val_frame"], frozen["x_cols"], frozen["cat_maps"]
        )
        raw_test, rule_test = score_rules(
            frozen["model"], frozen["test_frame"], frozen["x_cols"], frozen["cat_maps"]
        )
        print()
        print("Deterministic caps on frozen model (thin/unassigned → pull toward 0.5)")
        print(
            f"  VAL  raw ll={raw_val['logloss']:.4f} acc={raw_val['acc']:.3f}  "
            f"66%+ n={raw_val['n_66']} acc={_fmt(raw_val['acc_66'], 3)}"
        )
        print(
            f"  VAL  cap ll={rule_val['logloss']:.4f} acc={rule_val['acc']:.3f}  "
            f"66%+ n={rule_val['n_66']} acc={_fmt(rule_val['acc_66'], 3)}"
        )
        print(
            f"  TEST raw ll={raw_test['logloss']:.4f} acc={raw_test['acc']:.3f}  "
            f"66%+ n={raw_test['n_66']} acc={_fmt(raw_test['acc_66'], 3)}"
        )
        print(
            f"  TEST cap ll={rule_test['logloss']:.4f} acc={rule_test['acc']:.3f}  "
            f"66%+ n={rule_test['n_66']} acc={_fmt(rule_test['acc_66'], 3)}"
        )
        win_bundle = {
            "model": frozen["model"],
            "features": frozen["x_cols"],
            "cat_maps": frozen["cat_maps"],
            "metrics": {
                "trees": frozen["trees"],
                "n_val": frozen["val"]["n"],
                "val_logloss": frozen["val"]["logloss"],
                "val_acc": frozen["val"]["acc"],
                "n_test": frozen["test"]["n"],
                "logloss": frozen["test"]["logloss"],
                "acc": frozen["test"]["acc"],
                "brier": frozen["test"]["brier"],
                "n_features": frozen["n_features"],
                "k": frozen["k"],
                "rules_val_logloss": rule_val["logloss"],
                "rules_val_acc": rule_val["acc"],
                "rules_test_logloss": rule_test["logloss"],
                "rules_test_acc": rule_test["acc"],
            },
        }
        print()
        print(f"Saving hybrid artifacts under {HYBRID_DIR} (production artifacts untouched) ...")
        save_artifacts(
            {"win": win_bundle},
            extra_meta={
                "hybrid": True,
                "k": frozen["k"],
                "cluster_names": frozen["clusterer"].names,
                "style_stems": list(frozen["clusterer"].stems),
                "rules_enabled": True,
                "win_recipe": (
                    "production win recipe + FIT-only KMeans style clusters "
                    f"(k={frozen['k']}) + deterministic confidence caps"
                ),
                "stack_features": list(STACK_FEATURE_COLS),
                "baseline_val_logloss": baseline["val"]["logloss"],
                "baseline_test_acc": baseline["test"]["acc"],
            },
            directory=HYBRID_DIR,
        )
        cluster_path = os.path.join(HYBRID_DIR, "style_cluster.joblib")
        joblib.dump(frozen["clusterer"], cluster_path)
        print(f"  saved {cluster_path}")
        print("Predict a card with: python Models/predict_card.py --hybrid")
    else:
        print()
        print(
            "No k beat stacked-XGB VAL logloss. Hybrid artifacts not written. "
            "Production win.joblib is unchanged."
        )
        # Still save the best k>0 clusterer for inspection.
        clustered = [row for row in rows if row["k"] > 0]
        if clustered:
            inspect = min(clustered, key=lambda row: row["val"]["logloss"])
            path = os.path.join(HYBRID_DIR, "style_cluster_best_unpromoted.joblib")
            joblib.dump(inspect["clusterer"], path)
            print(f"  inspection clusterer ({inspect['name']}) → {path}")

    print("Done.")
    return 0


if __name__ == "__main__":
    raise SystemExit(run())
