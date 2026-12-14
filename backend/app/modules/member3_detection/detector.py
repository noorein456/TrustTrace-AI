
"""Anomaly and label-consistency analysis for tabular datasets."""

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

        weights = [
            self.weight_anomaly,
            self.weight_label,
            self.weight_missing,
        ]

        if any(weight < 0 for weight in weights):
            raise ValueError("indicator weights cannot be negative")

        if not np.isclose(sum(weights), 1.0):
            raise ValueError("indicator weights must sum to 1")


def _numeric_features(
    frame: pd.DataFrame,
    feature_columns: list[str],
) -> np.ndarray:
    converted = frame[feature_columns].apply(
        pd.to_numeric,
        errors="coerce",
    )

    converted = converted.replace(
        [np.inf, -np.inf],
        np.nan,
    )

    return converted.to_numpy(dtype=float)


def detect_records(
    data: pd.DataFrame,
    *,
    id_column: str = "record_id",
    label_column: str | None = None,
    config: DetectionConfig | None = None,
) -> list[dict[str, Any]]:

    cfg = config or DetectionConfig()
    cfg.validate()

    if data.empty:
        raise ValueError("Dataset must contain at least one record.")

    if id_column not in data.columns:
        raise ValueError(f"Missing required ID column: {id_column}")

    labels_present = bool(
        label_column and label_column in data.columns
    )

    # Missingness flags are used as a separate indicator, not as
    # ordinary features in the anomaly model.
    missing_columns = [
        column for column in data.columns
        if column.startswith("missing__")
    ]

    excluded = {id_column}

    if labels_present:
        excluded.add(label_column)

    excluded.update(missing_columns)

    feature_columns = [
        column for column in data.columns
        if column not in excluded
    ]

    if not feature_columns:
        raise ValueError("Dataset must contain at least one feature column.")

    X_raw = _numeric_features(data, feature_columns)

    if np.all(np.isnan(X_raw)):
        raise ValueError(
            "No usable numeric features were found. "
            "Check that the dataset has numeric or preprocessable columns."
        )

    # Use preserved original missingness flags when available.
    if missing_columns:
        missing_values = data[missing_columns].apply(
            pd.to_numeric,
            errors="coerce",
        ).fillna(0).to_numpy(dtype=float)

        missing_indicator = np.clip(
            missing_values.mean(axis=1),
            0,
            1,
        )
    else:
        # Fallback for datasets that still contain missing values.
        missing_indicator = np.isnan(X_raw).mean(axis=1)

    X = SimpleImputer(strategy="median").fit_transform(X_raw)
    X_scaled = StandardScaler().fit_transform(X)

    # Isolation Forest anomaly scores.
    if (
        len(data) < 3
        or np.all(np.std(X_scaled, axis=0) < 1e-12)
    ):
        anomaly = np.zeros(len(data), dtype=float)
    else:
        model = IsolationForest(
            contamination=cfg.contamination,
            random_state=cfg.random_state,
            n_estimators=100,
        )

        model.fit(X_scaled)

        raw_scores = -model.score_samples(X_scaled)

        low = float(raw_scores.min())
        high = float(raw_scores.max())

        if high > low:
            anomaly = (raw_scores - low) / (high - low)
        else:
            anomaly = np.zeros(len(data), dtype=float)

    # Label consistency is optional.
    label_inconsistency = None

    if labels_present and len(data) > 1:
        labels = (
            data[label_column]
            .fillna("<MISSING_LABEL>")
            .astype(str)
            .to_numpy()
        )

        k = min(cfg.neighbors + 1, len(data))

        nearest = NearestNeighbors(
            n_neighbors=k
        ).fit(X_scaled)

        indices = nearest.kneighbors(
            X_scaled,
            return_distance=False,
        )

        label_inconsistency = np.zeros(
            len(data),
            dtype=float,
        )

        for i, neighbor_indices in enumerate(indices):
            peers = [
                j for j in neighbor_indices if j != i
            ][:cfg.neighbors]

            if peers:
                label_inconsistency[i] = (
                    1.0 - np.mean(labels[peers] == labels[i])
                )

    # Only indicators that can actually be calculated contribute
    # to the final score. This avoids penalizing datasets without labels.
    available_weights = {
        "anomaly": cfg.weight_anomaly,
        "missingness": cfg.weight_missing,
    }

    if label_inconsistency is not None:
        available_weights["label"] = cfg.weight_label

    total_weight = sum(available_weights.values())

    if total_weight <= 0:
        raise ValueError("At least one detection indicator needs a positive weight.")

    normalized_weights = {
        name: weight / total_weight
        for name, weight in available_weights.items()
    }

    output = []
    record_ids = data[id_column].astype(str).tolist()

    for i, record_id in enumerate(record_ids):
        indicators = {
            "isolation_forest_anomaly": round(
                float(anomaly[i]), 6
            ),
            "knn_label_inconsistency": (
                round(float(label_inconsistency[i]), 6)
                if label_inconsistency is not None
                else None
            ),
            "missingness": round(
                float(missing_indicator[i]), 6
            ),
        }

        score = (
            normalized_weights["anomaly"] * anomaly[i]
            + normalized_weights["missingness"] * missing_indicator[i]
        )

        if label_inconsistency is not None:
            score += (
                normalized_weights["label"]
                * label_inconsistency[i]
            )

        reasons = []

        if anomaly[i] >= 0.60:
            reasons.append(
                "Feature values form an unusual pattern compared with other records."
            )

        if (
            label_inconsistency is not None
            and label_inconsistency[i] >= 0.50
        ):
            reasons.append(
                "The record's label differs from most nearby records."
            )

        if missing_indicator[i] > 0:
            reasons.append(
                "One or more original feature values were missing."
            )

        status = (
            "review_required"
            if score >= cfg.threshold
            else "not_flagged"
        )

        output.append({
            "record_id": record_id,
            "indicators": indicators,
            "suspiciousness_score": round(float(score), 6),
            "explanation": reasons or [
                "No strong suspiciousness indicators were detected."
            ],
            "review_status": status,
        })

    return output
