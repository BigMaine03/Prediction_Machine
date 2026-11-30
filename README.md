# UFC fight prediction machine

A leakage-aware UFC prediction stack: scrape [UFCStats](http://ufcstats.com), store fights in Postgres, roll point-in-time fighter features, then train four XGBoost models that first predict **fight shape** (strikes, takedowns, control) and only then **who wins**.

Odds are never used. This-fight actual stats are never used as win features. Every pre-fight number for fight *T* is computed from fights with `event_date` **strictly before** *T*.

---

## What the algorithm does

The model is not a single “who wins” tree on career averages. It is a **two-stage stack**:

1. Three regressors predict how the fight will look from each corner:
   - **SLpM** — significant strikes landed per minute
   - **TD** — takedowns landed
   - **Ctrl** — control time (seconds); printed on cards, **not** fed to win
2. A **win classifier** sees predicted SLpM and TD for both fighters, plus each fighter’s history (career / 18-month, not last-3 / last-5 copies), and outputs P(A wins).

At card time the same stack runs on both listing orders and the two win probabilities are averaged, so UFCStats putting the favorite (or the winner) first cannot bias the pick.

```
historical fights
        │
        ▼
point-in-time features (career / 18mo; last-3 / last-5 kept off win/SLpM)
        │
        ├──► SLpM model ──┐
        ├──► TD model   ──┼── stacked as extra win features
        └──► Ctrl model     (card only; not stacked)
        │
        ▼
   Win model  →  P(A wins), P(B wins)
```

---

## Pipeline

Four stages. Each one is a separate command. Later stages do not scrape; earlier stages do not train.

```
┌─────────────┐    ┌─────────────┐    ┌──────────────────┐    ┌─────────────┐
│  1. Scrape  │ →  │  2. Ingest  │ →  │  3. Features     │ →  │  4. Models  │
│  UFCStats   │    │  Postgres   │    │  facts + rolling │    │  train /    │
│             │    │  raw tables │    │  as-of-T views   │    │  predict    │
└─────────────┘    └─────────────┘    └──────────────────┘    └─────────────┘
 run_pipeline.py                         run_feature_pipeline.py
                                         │
                                         ├─ Layer 2  fighter_fight_facts
                                         └─ Layer 3  fighter_fight_features
                                                     fight_model_train
```

| Stage | Entry point | Writes |
|---|---|---|
| Scrape + ingest | `python run_pipeline.py` | `events`, `fights`, `fighters`, round totals, judges |
| Fighter bios | `python Scraper/scrape_fighter_bio_and_performance_stats.py` | `fighter_bio`, `fighter_performance_stats` |
| Facts + features | `python Features/run_feature_pipeline.py` | fact tables, `fighter_fight_features`, model views |
| Train | `python Models/train_baseline.py` | `Models/artifacts/{win,slpm,td,ctrl}.joblib` |
| Predict a card | `python Models/predict_card.py` | printed card + `card_picks` ledger (no fight rows) |

---

## Layer 1 — scrape and store

`Scraper/scrape_ufc_stats.py` walks UFCStats event/fight pages (Playwright + BeautifulSoup) and returns a nested dict per event: fighters, totals, round stats, judges, method, winner.

`Database/ingest_pipeline.py` inserts that payload in order: event → fighters → fight → metadata → totals → rounds → judges. The schema in `Database/create_tables.py` mirrors the scraper contract. Repeated scrapes of the same event URL do not duplicate the event.

Upcoming cards (no results yet) are a separate scraper, `Scraper/scrape_upcoming.py`, used only at predict time.

---

## Layer 2 — this-fight facts

`Features/build_fight_facts.py` turns raw rounds into one row per fighter per fight.

**Opponent-linked defense.** Absorbed strikes, TD defense, knockdowns taken, and control-against live on the *other* corner’s row. Strike defense is `100 − opponent accuracy`, and is NULL if the opponent attempted zero (not `0%`).

**Rates, not counts.** Volume is divided by `fight_seconds / 60`. Eighty strikes in 90 seconds is not the same as eighty in 25 minutes.

**Cardio is output sustainability, not “winning economically.”** A 0:20 round-3 KO does not count as a completed round 3. Distance cardio (R3/R1 or R5/R1) is only defined on fights that actually went the distance; a KO specialist with no distance fights gets NULL, not a fake 0.4.

These columns are **this-fight actuals**. They are labels when predicting SLpM/TD/ctrl. They are **not** win-model inputs until they have been rolled into pre-fight windows in Layer 3.

---

## Layer 3 — point-in-time features

`Features/build_fighter_features.py` builds one feature row per fighter × fight. For fight *T*, every rolling stat uses only that fighter’s fights with `event_date < T`.

### Windows

NC / DQ count toward activity (`fights_in_last_18mo`) but are excluded from performance averages (`is_valid_for_stats`).

| Prefix | Window |
|---|---|
| `career_*_avg` | All prior valid fights |
| `momentum_*_avg` | Prior valid fights in the trailing 18 months |
| `last3_*_avg` | Last 3 prior valid fights |
| `last5_*_avg` | Last 5 prior valid fights |

If a window is empty, the value **falls back to career** and a flag is set (`used_career_fallback_last5`, etc.). Debuts stay NULL on trends, not zero.

Trends:

- `trend_last5_vs_career_*` — recent form vs own baseline
- `trend_last3_vs_last5_*` — short-term acceleration

The same windows also roll defense, strike/TD/control diffs, per-minute rates, style mix (distance/clinch/ground %), and a TD funnel (`ctrl_per_td`, `ground_per_ctrl_min`, `sub_per_td`).

### History, opponent quality, class

On top of the windows:

- Streaks, last-3/5 record, finish / KO / sub / decision rates, method entropy (specialist vs mixed finisher)
- Days since last fight, stale flag (> 365 days), five-round and title counts
- **Tonight’s opponent as-of T** (`opp_asof_win_pct`, last-5, finish rate) — the opponent’s own pre-fight record, not a ranking
- **Strength of schedule** — mean quality of *past* opponents, each frozen as of that past date
- First time in class, class switch, move up/down

Column names are the single source of truth in `Features/feature_columns.py`.

### Training table: two rows per fight

UFCStats often lists the winner first, so `fighter1` is not a random corner. Through the late 2000s, fighter1 won essentially every fight on the page.

`fight_model_rows` keeps page order for **inspection**. Training uses **`fight_model_train`**:

| `orientation` | Slot A | Slot B | `y_a_win` |
|---|---|---|---|
| `page` | page fighter1 | page fighter2 | 1 iff fighter1 won |
| `swapped` | page fighter2 | page fighter1 | 1 iff fighter2 won |

Diffs flip sign on the swapped row. Draws / NC leave `y_a_win` NULL. After the swap, slot-A win rate is ~50% in every era, including the 1990s.

Matchup products (expected TD/strike volume given the other person’s defense, reach × opponent distance %, ground % × TD attempts) are computed on this wide table.

**Train on `fight_model_train`. Do not train `y_fighter1_win` on `fight_model_rows`.**

Further column-level notes: [`Features/FEATURE_SLICE.md`](Features/FEATURE_SLICE.md).

---

## Layer 4 — the models

`Models/train_baseline.py` is the training algorithm.

### Era split (edit the three dates at the top of the file)

| Slice | Dates | Job |
|---|---|---|
| Dropped | before 2015-01-01 | Different sport / thinner roster |
| **FIT** | 2015 ≤ date < 2024 | Learn |
| **VAL** | 2024 | Early stopping only (how many trees) |
| **TEST** | 2025+ | Held-out exam. Never used to pick trees |

Time is the unit of leakage. There is no random split.

### Two feature recipes

| Models | Columns |
|---|---|
| Win, SLpM | Pre-grappling recipe: no matchup products, class-change flags, style entropy, TD-funnel, or last-3 / last-5 windows |
| TD, Ctrl | Full `fight_model_train` column set except ids/labels |

### Sample weights (FIT only)

Debuts and thin history count less while learning, not on the exam:

| Situation | Weight |
|---|---|
| Either side is a debut | 0.35 |
| Either side has &lt; 5 UFC fights, or no known prior opponents | 0.55 |
| Otherwise | 1.0 |

A second win model is also fit on veteran-only fights (both ≥ 5 UFC fights) as a diagnostic. The saved production artifact is the weighted model on all FIT rows.

### Stacking: how win sees fight shape without cheating

Win must not train on this-fight actual SLpM / TD — those are only known after the bell.

The script manufactures **out-of-sample** stat predictions and concatenates six extra columns:

`stack_a_slpm`, `stack_b_slpm`, `stack_diff_slpm`, and the same for `td`. Control is still predicted for the card; it is not a win feature (it does not beat a career-average baseline).

Slot B’s stacked value is the **swapped row’s** slot-A prediction, so both orientations stay consistent.

| Split | Where stacked preds come from |
|---|---|
| FIT | Walk-forward by year: a 2019 fight is predicted by a model trained only on fights **before 2019** |
| VAL / TEST | The production stat models (trained on FIT, stopped on 2024) |

A 2019 FIT row is never in its own SLpM/TD model. That is the leakage fence.

Walk-forward: for year *Y*, train on years &lt; *Y*. If there is enough history, an inner 6-month holdout picks the tree count; otherwise a fixed 150 trees.

### Estimators

All four are XGBoost (`max_depth=5`, `learning_rate=0.05`, `subsample=0.85`, `colsample_bytree=0.5`, `min_child_weight=12`, up to 500 trees, stop after 40 rounds of no VAL improvement).

Win is scored on **page orientation only** on TEST (one row per fight). Compared against a coin flip and a “higher career win% is the favorite” rule. Calibration is printed: when the model said ~65%, did ~65% actually win?

Artifacts land in `Models/artifacts/`:

- `win.joblib`, `slpm.joblib`, `td.joblib`, `ctrl.joblib` — model, feature list, category maps, metrics
- `meta.json` — era dates and TEST numbers

`Models/ablate_win_groups.py` drops feature families (last-3, last-5, stack, cardio, SOS, …) one at a time **without** overwriting those artifacts. Rank families on VAL; quote TEST only after the recipe is frozen.

### Hybrid (style clusters + rules)

`python Models/train_hybrid.py` adds a third layer on top of the stacked win model **without** overwriting production artifacts:

1. **Unsupervised.** KMeans on FIT page-orientation as-of-T career stats (SLpM, TD attempts, TDD, control, distance/ground mix, KO/sub rates, pace). Debuts stay unassigned. Centroids are frozen and applied to VAL/TEST/cards.
2. **Supervised.** Those cluster ids + distances become extra win columns. `k` is frozen on VAL page logloss.
3. **Deterministic caps.** After P(A wins) is produced, thin history / unassigned style / missing core stats cannot be high-confidence (pulled toward 0.5).

Writes `Models/artifacts/hybrid/{win.joblib,style_cluster.joblib,meta.json,k_sweep.csv}`. Predict with `python Models/predict_card.py --hybrid`.

First sweep (k=4,5,6,8): k=8 won VAL logloss (0.653 → 0.644) and lost TEST (acc 63.0% → 61.1%). Production `win.joblib` is unchanged. Use `--hybrid` only as an experiment, not as the card model, until TEST confirms.

---

## Predicting a card

`python Models/predict_card.py` does **not** read `fight_model_train` and writes **no** fight rows.

1. Scrape the next UFCStats upcoming card (or `--event-url`, `--index`, or a manual `--fighter-a` / `--fighter-b` pair).
2. Load historical `fighter_fight_facts`.
3. Append a **dummy fight** at the event date for each bout, so the last *completed* fight is in X and this bout is not. Dummy rows are in-memory only.
4. Recompute Layer 3 features with `compute_pre_fight_features`.
5. Build page + swapped model rows, add matchup products.
6. Run SLpM / TD / Ctrl on both orientations. Attach stacked SLpM/TD (and ctrl for the printed card). Win only sees SLpM/TD stack columns.
7. Run win, then symmetrize:

   `P(A wins) = ½ × (P_page(A) + (1 − P_swap(A)))`

8. Print P(win), predicted SLpM / TD / control for both corners. Classify the pick: TOSSUP at a displayed 50.0/50.0 (not counted), otherwise the side above 50%, with a 66%+ high-confidence tag.
9. Upsert into `card_picks`. Later, `python Models/predict_card.py --ledger` scores pending picks against completed fights in the DB.

Fighters not yet in the database get debut features (mostly NULL / fallback), not invented stats.

---

## Design rules

These are the constraints the code is written around, not optional style.

1. **No look-ahead.** Features for fight *T* use only `event_date < T`.
2. **No this-fight actuals as win X.** Stacked *predictions* only.
3. **No page-order training as-is.** Two orientations; TEST scored on page only.
4. **No random split.** FIT / VAL / TEST are dates.
5. **No odds.**
6. **Debuts are downweighted, not dropped.** Empty last-N windows fall back to career and are flagged.
7. **Defense is the other person.** Absorbed volume is paired from the opponent row.
8. **Counts are not rates.** Denominator is fight minutes.
9. **NC/DQ are activity, not performance.**
10. **Bio age is not a feature.** Profile age is a current snapshot and would leak.

---

## Held-out snapshot

From the last `Models/artifacts/meta.json` (TEST = 2025+, ~850 fights). These move when you retrain.

| Model | TEST metric | Baseline |
|---|---|---|
| Win (296 features) | logloss 0.653, acc 64.1% | coin flip; higher career win% (57.0%) |
| Win, both veterans (≥5 fights) | acc 65.3% (weighted model) | — |
| SLpM | MAE 2.26 | career SLpM avg 2.57 |
| TD | MAE 1.18 | career TD avg 1.21 |
| Ctrl | MAE 116s | career ctrl avg 115s |

VAL logloss is 0.648 (was 0.647 on the 670-column recipe) — trees were still stopped on 2024, not on TEST. Control still does not beat its career-average baseline, so it is predicted for the card and **not** stacked into win. Last-3 / last-5 windows stay in `fight_model_train` for inspection and for the TD/ctrl models.

---

## Project layout

```
run_pipeline.py                 scrape UFCStats → ingest
Scraper/
  scrape_ufc_stats.py           historical events / fights
  scrape_upcoming.py            next card (no results)
  scrape_fighter_bio_and_performance_stats.py
Database/
  db.py                         Postgres connection
  create_tables.py              raw schema
  create_fact_tables.py         Layer 2 DDL
  create_feature_tables.py      Layer 3 DDL + fight_model_* views
  ingest_pipeline.py            insert order
Features/
  run_feature_pipeline.py       facts then features
  build_fight_facts.py          Layer 2
  build_fighter_features.py     Layer 3 (no look-ahead)
  feature_columns.py            column names, recipes, matchup products
  FEATURE_SLICE.md              feature-level design notes
Models/
  train_baseline.py             era split, stack, fit, save
  predict_card.py               upcoming card + ledger
  card_ledger.py                log / score picks
  ablate_win_groups.py          leave-one-family-out
  artifacts/                    joblib + meta.json
```

---

## Setup

Postgres, Python 3.9+, and:

```text
pandas numpy scikit-learn xgboost joblib psycopg2-binary
playwright beautifulsoup4 requests
```

```bash
pip install pandas numpy scikit-learn xgboost joblib psycopg2-binary playwright beautifulsoup4 requests
playwright install chromium
```

Point `Database/db.py` at your database (default DSN is local). Then:

```bash
# 1. Raw schema
python Database/create_tables.py

# 2. Historical fights (slow — live UFCStats)
python run_pipeline.py

# 3. Height / reach (used as ape-index diffs)
python Scraper/scrape_fighter_bio_and_performance_stats.py

# 4. Facts, rolling features, training view
python Features/run_feature_pipeline.py

# 5. Fit the four models
python Models/train_baseline.py

# 6. Next UFCStats card
python Models/predict_card.py
python Models/predict_card.py --list
python Models/predict_card.py --index 1
python Models/predict_card.py --event-url http://ufcstats.com/event-details/...
python Models/predict_card.py --fighter-a "Dan Hooker" --fighter-b "Salahdine Parnasse"
python Models/predict_card.py --ledger
```

Use the same Python env that has pandas (Anaconda is fine if the system `python3` does not).

---

## Data flow (training one pass)

```
UFCStats HTML
    → events / fights / fighters / rounds
    → fighter_fight_facts          (this-fight actuals + defense + rates)
    → fighter_fight_features       (as-of-T windows, SOS, cardio, class)
    → fight_model_train            (page + swapped; a_* / b_* / diff_* / y_*)
    → time_slices
         ├─ SLpM / TD / Ctrl on FIT, stop on VAL, score on TEST
         ├─ walk-forward OOF stats on FIT
         ├─ production stat preds on VAL/TEST
         └─ Win on stacked columns
    → Models/artifacts/*.joblib
```
