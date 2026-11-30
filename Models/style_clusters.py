"""FIT-only fighter style clusters from as-of-T career stats.

KMeans is fit on FIT page-orientation corners with enough history.
Centroids are frozen and applied to VAL / TEST / cards. This-fight actuals
are never used. Debuts and thin rows stay unassigned (cluster -1, NaN distances)
so the tree can see "unknown style" instead of an imputed archetype.

Usage
-----
  from Models.style_clusters import StyleClusterer, attach_style_clusters
  clusterer = StyleClusterer(n_clusters=6).fit(fit_df)
  frame = attach_style_clusters(frame, clusterer)
"""

import numpy as np
import pandas as pd
from sklearn.cluster import KMeans
from sklearn.impute import SimpleImputer
from sklearn.preprocessing import StandardScaler


# As-of-T career stems (no last-3 / last-5, no this-fight rates).
STYLE_STEMS = (
    "career_sig_str_landed_pm_avg",
    "career_td_attempted_pm_avg",
    "career_td_defense_avg",
    "career_ctrl_seconds_pm_avg",
    "career_distance_pct_avg",
    "career_ground_pct_avg",
    "career_ko_rate",
    "career_sub_rate",
    "career_strike_defense_avg",
    "career_pace_avg",
)

MIN_STYLE_FEATURES = 6
MIN_FIGHTS_FOR_CLUSTER = 2
UNASSIGNED = -1.0

_STYLE_MARKERS = (
    "style_cluster",
    "style_assigned",
    "style_min_d",
    "style_same_cluster",
    "style_d",
)


def is_style_feature(name):
    return any(marker in name for marker in _STYLE_MARKERS)


def style_feature_columns(frame):
    return [col for col in frame.columns if is_style_feature(col)]


def _numeric_side(frame, side):
    """Return a stem-named matrix so A and B corners share the same columns."""
    pieces = {}
    for stem in STYLE_STEMS:
        col = f"{side}_{stem}"
        if col in frame.columns:
            pieces[stem] = pd.to_numeric(frame[col], errors="coerce")
        else:
            pieces[stem] = pd.Series(np.nan, index=frame.index, dtype="float64")
    return pd.DataFrame(pieces, index=frame.index)


def _assigned_mask(frame, side, values):
    n_obs = values.notna().sum(axis=1)
    n_fights = pd.to_numeric(
        frame[f"{side}_career_fights_count"] if f"{side}_career_fights_count" in frame.columns
        else pd.Series(np.nan, index=frame.index),
        errors="coerce",
    ).fillna(0)
    assigned = (n_obs >= MIN_STYLE_FEATURES) & (n_fights >= MIN_FIGHTS_FOR_CLUSTER)
    debut_col = f"{side}_debut_flag"
    if debut_col in frame.columns:
        debut = frame[debut_col].fillna(False)
        if debut.dtype == object:
            debut = debut.astype(str).str.lower().isin(("true", "1", "t", "yes"))
        assigned = assigned & ~debut.astype(bool)
    return assigned.to_numpy()


def _page_frame(frame):
    if "orientation" in frame.columns:
        page = frame[frame["orientation"] == "page"]
        if not page.empty:
            return page
    return frame


def _name_clusters(centroid_raw):
    """Label centroids from z-scored raw-unit profiles."""
    raw = pd.DataFrame(centroid_raw, columns=list(STYLE_STEMS))
    std = raw.std(axis=0).replace(0, np.nan)
    z = (raw - raw.mean(axis=0)) / std
    z = z.fillna(0.0)
    names = []
    used = {}
    for i in z.index:
        row = z.loc[i]
        slpm = float(row["career_sig_str_landed_pm_avg"])
        td = float(row["career_td_attempted_pm_avg"])
        ctrl = float(row["career_ctrl_seconds_pm_avg"])
        dist = float(row["career_distance_pct_avg"])
        ground = float(row["career_ground_pct_avg"])
        ko = float(row["career_ko_rate"])
        sub = float(row["career_sub_rate"])
        if td >= 0.55 and (ctrl >= 0.25 or ground >= 0.25):
            name = "wrestler"
        elif sub >= 0.70:
            name = "submission"
        elif ko >= 0.55 and slpm >= 0.15:
            name = "power_striker"
        elif slpm >= 0.55 and td <= 0.10:
            name = "volume_striker"
        elif dist >= 0.50 and td <= 0.20:
            name = "striker"
        elif ctrl >= 0.55 and dist <= 0.10:
            name = "pressure"
        else:
            name = "mixed"
        count = used.get(name, 0) + 1
        used[name] = count
        names.append(name if count == 1 else f"{name}_{count}")
    return names


class StyleClusterer:
    def __init__(self, n_clusters=6, random_state=42, n_init=10):
        self.n_clusters = int(n_clusters)
        self.random_state = int(random_state)
        self.n_init = n_init
        self.stems = list(STYLE_STEMS)
        self.imputer = None
        self.scaler = None
        self.kmeans = None
        self.names = []
        self.centroid_raw = None
        self.n_fit_vectors = 0
        self.cluster_sizes = []

    def fit(self, frame):
        page = _page_frame(frame)
        blocks = []
        for side in ("a", "b"):
            values = _numeric_side(page, side)
            assigned = _assigned_mask(page, side, values)
            if assigned.any():
                blocks.append(values.loc[values.index[assigned]])
        if not blocks:
            raise ValueError("No assigned fighter vectors to fit style clusters.")
        train = pd.concat(blocks, axis=0, ignore_index=True)
        k = min(self.n_clusters, max(2, len(train) // 30))
        if k != self.n_clusters:
            self.n_clusters = k
        self.imputer = SimpleImputer(strategy="median")
        filled = self.imputer.fit_transform(train)
        self.scaler = StandardScaler()
        scaled = self.scaler.fit_transform(filled)
        self.kmeans = KMeans(
            n_clusters=self.n_clusters,
            n_init=self.n_init,
            random_state=self.random_state,
        )
        labels = self.kmeans.fit_predict(scaled)
        self.centroid_raw = self.scaler.inverse_transform(self.kmeans.cluster_centers_)
        self.names = _name_clusters(self.centroid_raw)
        self.n_fit_vectors = int(len(train))
        counts = np.bincount(labels, minlength=self.n_clusters)
        self.cluster_sizes = [int(n) for n in counts]
        return self

    def _transform_side(self, frame, side):
        n = len(frame)
        k = self.n_clusters
        labels = np.full(n, UNASSIGNED, dtype="float64")
        dist = np.full((n, k), np.nan, dtype="float64")
        assigned = np.zeros(n, dtype=bool)
        if n == 0:
            return labels, dist, assigned
        values = _numeric_side(frame, side)
        assigned = _assigned_mask(frame, side, values)
        if not assigned.any():
            return labels, dist, assigned
        filled = self.imputer.transform(values.iloc[np.flatnonzero(assigned)])
        scaled = self.scaler.transform(filled)
        labels[assigned] = self.kmeans.predict(scaled).astype("float64")
        dist[assigned] = self.kmeans.transform(scaled)
        return labels, dist, assigned

    def profile_table(self):
        raw = pd.DataFrame(self.centroid_raw, columns=list(STYLE_STEMS))
        raw.insert(0, "cluster", np.arange(self.n_clusters))
        raw.insert(1, "name", self.names)
        raw.insert(2, "n_fit", self.cluster_sizes)
        return raw

    def name_for(self, cluster_id):
        if cluster_id is None or (isinstance(cluster_id, float) and np.isnan(cluster_id)):
            return "unassigned"
        idx = int(cluster_id)
        if idx < 0 or idx >= len(self.names):
            return "unassigned"
        return self.names[idx]


def attach_style_clusters(frame, clusterer):
    """Add a_/b_/diff style cluster columns. Leaves original columns in place."""
    out = frame.copy()
    k = clusterer.n_clusters
    for side in ("a", "b"):
        labels, dist, assigned = clusterer._transform_side(out, side)
        out[f"{side}_style_cluster"] = labels
        out[f"{side}_style_assigned"] = assigned.astype("float64")
        min_d = np.full(len(out), np.nan, dtype="float64")
        if assigned.any():
            min_d[assigned] = dist[assigned].min(axis=1)
        out[f"{side}_style_min_d"] = min_d
        for i in range(k):
            out[f"{side}_style_d{i}"] = dist[:, i]
    a_ok = out["a_style_assigned"] == 1.0
    b_ok = out["b_style_assigned"] == 1.0
    same = a_ok & b_ok & (out["a_style_cluster"] == out["b_style_cluster"])
    out["style_same_cluster"] = same.astype("float64")
    out.loc[~(a_ok & b_ok), "style_same_cluster"] = np.nan
    for i in range(k):
        out[f"diff_style_d{i}"] = out[f"a_style_d{i}"] - out[f"b_style_d{i}"]
    out["diff_style_min_d"] = out["a_style_min_d"] - out["b_style_min_d"]
    return out


def print_cluster_profile(clusterer):
    table = clusterer.profile_table()
    print(
        f"  Style clusters: k={clusterer.n_clusters}  "
        f"fit vectors={clusterer.n_fit_vectors}  "
        f"(FIT page corners, ≥{MIN_FIGHTS_FOR_CLUSTER} fights, "
        f"≥{MIN_STYLE_FEATURES}/{len(STYLE_STEMS)} stats)"
    )
    show = [
        "cluster",
        "name",
        "n_fit",
        "career_sig_str_landed_pm_avg",
        "career_td_attempted_pm_avg",
        "career_td_defense_avg",
        "career_ctrl_seconds_pm_avg",
        "career_distance_pct_avg",
        "career_ground_pct_avg",
        "career_ko_rate",
        "career_sub_rate",
    ]
    view = table[show].copy()
    for col in view.columns:
        if col in ("cluster", "name", "n_fit"):
            continue
        view[col] = view[col].map(lambda x: f"{float(x):.2f}")
    print(view.to_string(index=False))
