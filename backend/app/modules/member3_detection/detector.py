"""Anomaly and label-consistency analysis for tabular training data."""
from __future__ import annotations

from dataclasses import dataclass
from typing import Any
import numpy as np
import pandas as pd
from sklearn.ensemble import IsolationForest
from sklearn.impute import SimpleImputer
from sklearn.neighbors import NearestNeighbors
from sklearn.preprocessing import StandardScaler

@dataclass(frozen=True)
class DetectionConfig:
    contamination: float = 0.08
    neighbors: int = 5
    threshold: float = 0.60
    weight_anomaly: float = 0.50
    weight_label: float = 0.35
    weight_missing: float = 0.15
    random_state: int = 42

    def validate(self) -> None:
        if not 0 < self.contamination <= 0.5:
            raise ValueError("contamination must be in (0, 0.5]")
        if self.neighbors < 1:
            raise ValueError("neighbors must be at least 1")
        if not 0 <= self.threshold <= 1:
            raise ValueError("threshold must be between 0 and 1")
        weights = [self.weight_anomaly, self.weight_label, self.weight_missing]
        if any(w < 0 for w in weights) or not np.isclose(sum(weights), 1.0):
            raise ValueError("indicator weights must be nonnegative and sum to 1")


def _numeric_features(frame: pd.DataFrame, feature_columns: list[str]) -> np.ndarray:
    converted = frame[feature_columns].apply(pd.to_numeric, errors="coerce")
    # Replace infinities with missing values so the imputer can handle them.
    return converted.replace([np.inf, -np.inf], np.nan).to_numpy(dtype=float)


def detect_records(data: pd.DataFrame, *, id_column: str = "record_id",
                   label_column: str = "label", config: DetectionConfig | None = None) -> list[dict[str, Any]]:
    """Score every row without modifying the caller's DataFrame.

    Anomaly and missingness indicators are in [0,1]. Label inconsistency is
    1 - the fraction of neighbors sharing the row's label. The final score is
    0.50*anomaly + 0.35*label_inconsistency + 0.15*missingness by default.
    """
    cfg = config or DetectionConfig()
    cfg.validate()
    if data.empty:
        raise ValueError("dataset must contain at least one record")
    if id_column not in data.columns:
        raise ValueError(f"missing required ID column: {id_column}")
    feature_columns = [c for c in data.columns if c not in {id_column, label_column}]
    if not feature_columns:
        raise ValueError("dataset must contain at least one feature column")
    X_raw = _numeric_features(data, feature_columns)
    if np.all(np.isnan(X_raw)):
        raise ValueError("feature columns contain no numeric values")
    missing_indicator = np.isnan(X_raw).mean(axis=1)
    X = SimpleImputer(strategy="median").fit_transform(X_raw)
    X_scaled = StandardScaler().fit_transform(X)

    if len(data) < 3 or np.all(np.std(X_scaled, axis=0) < 1e-12):
        anomaly = np.zeros(len(data), dtype=float)
    else:
        model = IsolationForest(contamination=min(cfg.contamination, 0.5),
                                random_state=cfg.random_state, n_estimators=100)
        model.fit(X_scaled)
        raw = -model.score_samples(X_scaled)
        low, high = float(raw.min()), float(raw.max())
        anomaly = (raw - low) / (high - low) if high > low else np.zeros(len(data))

    label_inconsistency = np.zeros(len(data), dtype=float)
    labels_present = label_column in data.columns
    if labels_present and len(data) > 1:
        labels = data[label_column].fillna("<MISSING_LABEL>").astype(str).to_numpy()
        k = min(cfg.neighbors + 1, len(data))
        neighbors = NearestNeighbors(n_neighbors=k).fit(X_scaled)
        indices = neighbors.kneighbors(X_scaled, return_distance=False)
        for i, row in enumerate(indices):
            peer_indices = [j for j in row if j != i][:cfg.neighbors]
            if peer_indices:
                label_inconsistency[i] = 1.0 - np.mean(labels[peer_indices] == labels[i])

    out = []
    ids = data[id_column].astype(str).tolist()
    for i, rid in enumerate(ids):
        indicators = {
            "isolation_forest_anomaly": round(float(anomaly[i]), 6),
            "knn_label_inconsistency": round(float(label_inconsistency[i]), 6),
            "missingness": round(float(missing_indicator[i]), 6),
        }
        score = (cfg.weight_anomaly * anomaly[i] + cfg.weight_label * label_inconsistency[i]
                 + cfg.weight_missing * missing_indicator[i])
        reasons = []
        if anomaly[i] >= 0.60: reasons.append("feature pattern is unusual compared with the dataset")
        if label_inconsistency[i] >= 0.50: reasons.append("label differs from most nearby records")
        if missing_indicator[i] > 0: reasons.append("one or more feature values are missing or non-numeric")
        status = "review_required" if score >= cfg.threshold else "not_flagged"
        out.append({"record_id": rid, "indicators": indicators, "suspiciousness_score": round(float(score), 6),
                    "explanation": reasons or ["no strong suspiciousness indicators detected"],
                    "review_status": status})
    return out
