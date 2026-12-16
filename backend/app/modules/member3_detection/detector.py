
"""Anomaly and label-consistency analysis for tabular datasets.

The detector uses:
1. Isolation Forest for unusual feature patterns.
2. K-nearest neighbours for label inconsistency.
3. Original missingness information for data-quality analysis.
4. Independent evidence checks before flagging a record.

A high relative score alone is not proof of suspicious activity.
"""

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
            raise ValueError(
                "contamination must be in (0, 0.5]"
            )

        if self.neighbors < 1:
            raise ValueError(
                "neighbors must be at least 1"
            )

        if not 0 <= self.threshold <= 1:
            raise ValueError(
                "threshold must be between 0 and 1"
            )

        weights = [
            self.weight_anomaly,
            self.weight_label,
            self.weight_missing,
        ]

        if any(weight < 0 for weight in weights):
            raise ValueError(
                "indicator weights cannot be negative"
            )

        if not np.isclose(sum(weights), 1.0):
            raise ValueError(
                "indicator weights must sum to 1"
            )


def _numeric_features(
    frame: pd.DataFrame,
    feature_columns: list[str],
) -> np.ndarray:
    """Convert feature columns to numeric values safely."""

    converted = frame[feature_columns].apply(
        pd.to_numeric,
        errors="coerce",
    )

    converted = converted.replace(
        [np.inf, -np.inf],
        np.nan,
    )

    return converted.to_numpy(dtype=float)


def _calculate_feature_outliers(
    values: np.ndarray,
) -> np.ndarray:
    """Count robustly extreme feature values for each record.

    Median absolute deviation is used instead of standard deviation
    because it is less affected by extreme values.
    """

    outlier_counts = np.zeros(
        len(values),
        dtype=int,
    )

    for column_index in range(values.shape[1]):
        column = values[:, column_index]

        valid_values = column[
            np.isfinite(column)
        ]

        if len(valid_values) == 0:
            continue

        median = float(
            np.median(valid_values)
        )

        mad = float(
            np.median(
                np.abs(valid_values - median)
            )
        )

        robust_scale = 1.4826 * mad

        if robust_scale <= 1e-12:
            continue

        deviations = np.abs(
            column - median
        ) / robust_scale

        outlier_counts += (
            deviations >= 4.0
        ).astype(int)

    return outlier_counts


def _calculate_anomaly_scores(
    X_scaled: np.ndarray,
    config: DetectionConfig,
) -> np.ndarray:
    """Calculate robust Isolation Forest anomaly scores.

    Unlike min-max scaling, this does not automatically force the
    most unusual record to receive an anomaly score of 1.
    """

    record_count = len(X_scaled)

    if (
        record_count < 3
        or np.all(
            np.std(X_scaled, axis=0) < 1e-12
        )
    ):
        return np.zeros(
            record_count,
            dtype=float,
        )

    model = IsolationForest(
        contamination=config.contamination,
        random_state=config.random_state,
        n_estimators=100,
    )

    model.fit(X_scaled)

    raw_scores = -model.score_samples(
        X_scaled
    )

    median_score = float(
        np.median(raw_scores)
    )

    mad = float(
        np.median(
            np.abs(raw_scores - median_score)
        )
    )

    robust_scale = 1.4826 * mad

    if robust_scale <= 1e-12:
        return np.zeros(
            record_count,
            dtype=float,
        )

    robust_deviation = np.maximum(
        0.0,
        (raw_scores - median_score) / robust_scale,
    )

    # A score of 1 represents an exceptionally unusual observation.
    # It is not a probability of manipulation.
    anomaly = np.clip(
        robust_deviation / 6.0,
        0.0,
        1.0,
    )

    return anomaly


def _calculate_label_inconsistency(
    X_scaled: np.ndarray,
    labels: np.ndarray,
    neighbors: int,
) -> np.ndarray:
    """Measure disagreement with nearby records."""

    record_count = len(X_scaled)

    inconsistency = np.zeros(
        record_count,
        dtype=float,
    )

    if record_count <= 1:
        return inconsistency

    k = min(
        neighbors + 1,
        record_count,
    )

    nearest = NearestNeighbors(
        n_neighbors=k,
        metric="euclidean",
    )

    nearest.fit(X_scaled)

    indices = nearest.kneighbors(
        X_scaled,
        return_distance=False,
    )

    for i, neighbor_indices in enumerate(indices):
        peers = [
            j
            for j in neighbor_indices
            if j != i
        ][:neighbors]

        if peers:
            inconsistency[i] = (
                1.0
                - np.mean(
                    labels[peers] == labels[i]
                )
            )

    return inconsistency


def detect_records(
    data: pd.DataFrame,
    *,
    id_column: str = "record_id",
    label_column: str | None = None,
    config: DetectionConfig | None = None,
) -> list[dict[str, Any]]:
    """Analyse records and return scores, explanations and statuses."""

    cfg = config or DetectionConfig()
    cfg.validate()

    if data.empty:
        raise ValueError(
            "Dataset must contain at least one record."
        )

    if id_column not in data.columns:
        raise ValueError(
            f"Missing required ID column: {id_column}"
        )

    labels_present = bool(
        label_column
        and label_column in data.columns
    )

    # Missingness indicator columns are generated during preprocessing.
    missing_columns = [
        column
        for column in data.columns
        if column.startswith("missing__")
    ]

    excluded = {id_column}

    if labels_present:
        excluded.add(label_column)

    excluded.update(missing_columns)

    feature_columns = [
        column
        for column in data.columns
        if column not in excluded
    ]

    if not feature_columns:
        raise ValueError(
            "Dataset must contain at least one feature column."
        )

    # Convert features to numeric values.
    X_raw = _numeric_features(
        data,
        feature_columns,
    )

    if np.all(np.isnan(X_raw)):
        raise ValueError(
            "No usable numeric features were found. "
            "Check that the dataset has numeric or preprocessable columns."
        )

    # Calculate missingness before imputation.
    if missing_columns:
        missing_values = (
            data[missing_columns]
            .apply(
                pd.to_numeric,
                errors="coerce",
            )
            .fillna(0)
            .to_numpy(dtype=float)
        )

        missing_indicator = np.clip(
            missing_values.mean(axis=1),
            0,
            1,
        )

    else:
        missing_indicator = np.isnan(
            X_raw
        ).mean(axis=1)

    # Preserve original feature missingness and calculate
    # feature-level outliers before filling missing values.
    feature_outlier_count = (
        _calculate_feature_outliers(X_raw)
    )

    # Impute and standardise features for machine learning.
    X = SimpleImputer(
        strategy="median"
    ).fit_transform(X_raw)

    X_scaled = StandardScaler().fit_transform(X)

    # Isolation Forest anomaly scores.
    anomaly = _calculate_anomaly_scores(
        X_scaled,
        cfg,
    )

    # Label consistency is optional.
    label_inconsistency = None

    if labels_present and len(data) > 1:
        labels = (
            data[label_column]
            .fillna("<MISSING_LABEL>")
            .astype(str)
            .to_numpy()
        )

        label_inconsistency = (
            _calculate_label_inconsistency(
                X_scaled,
                labels,
                cfg.neighbors,
            )
        )

    # Only indicators that can actually be calculated contribute
    # to the final score.
    available_weights = {
        "anomaly": cfg.weight_anomaly,
        "missingness": cfg.weight_missing,
    }

    if label_inconsistency is not None:
        available_weights["label"] = (
            cfg.weight_label
        )

    total_weight = sum(
        available_weights.values()
    )

    if total_weight <= 0:
        raise ValueError(
            "At least one detection indicator needs a positive weight."
        )

    normalized_weights = {
        name: weight / total_weight
        for name, weight in available_weights.items()
    }

    output = []

    record_ids = (
        data[id_column]
        .astype(str)
        .tolist()
    )

    # Evaluate each record.
    for i, record_id in enumerate(record_ids):

        indicators = {
            "isolation_forest_anomaly": round(
                float(anomaly[i]),
                6,
            ),

            "knn_label_inconsistency": (
                round(
                    float(label_inconsistency[i]),
                    6,
                )
                if label_inconsistency is not None
                else None
            ),

            "missingness": round(
                float(missing_indicator[i]),
                6,
            ),
        }

        # Calculate the weighted suspiciousness score.
        score = (
            normalized_weights["anomaly"]
            * anomaly[i]
            +
            normalized_weights["missingness"]
            * missing_indicator[i]
        )

        if label_inconsistency is not None:
            score += (
                normalized_weights["label"]
                * label_inconsistency[i]
            )

        # -----------------------------------------------------
        # Evidence checks
        # -----------------------------------------------------

        strong_anomaly = (
            anomaly[i] >= 0.60
        )

        strong_label_signal = (
            label_inconsistency is not None
            and label_inconsistency[i] >= 0.80
        )

        strong_feature_signal = (
            feature_outlier_count[i] >= 2
        )

        strong_missingness_signal = (
            missing_indicator[i] >= 0.50
        )

        reasons = []

        if strong_anomaly:
            reasons.append(
                "The record has an unusually high feature-pattern "
                "anomaly score compared with the dataset."
            )

        if strong_feature_signal:
            reasons.append(
                f"At least two feature values are extreme relative "
                f"to their own robust distributions "
                f"({int(feature_outlier_count[i])} fields)."
            )

        if strong_label_signal:
            reasons.append(
                "Its target value differs from at least 80% of its "
                "nearest feature-space neighbours. Verify the label "
                "against the original source record."
            )

        if missing_indicator[i] > 0:
            reasons.append(
                f"{missing_indicator[i]:.0%} of the original feature "
                "values were missing before preprocessing. "
                "This is a data-quality concern, not proof "
                "of manipulation."
            )

        # -----------------------------------------------------
        # Final decision
        # -----------------------------------------------------

        # A record must have a strong anomaly AND at least one
        # independent supporting signal.
        #
        # Missingness alone cannot flag a record.
        has_supporting_evidence = (
            strong_feature_signal
            or strong_label_signal
            or strong_missingness_signal
        )

        has_strong_evidence = (
            strong_anomaly
            and has_supporting_evidence
        )

        status = (
            "review_required"
            if (
                score >= cfg.threshold
                and has_strong_evidence
            )
            else "not_flagged"
        )

        # -----------------------------------------------------
        # Human-readable explanation
        # -----------------------------------------------------

        if status == "review_required":
            explanation = reasons[:2]

        elif reasons:
            explanation = [
                "A data-quality or unusual-pattern observation "
                "was found, but it did not meet the suspiciousness "
                "evidence threshold."
            ]

            explanation.extend(
                reasons[:1]
            )

        else:
            explanation = [
                "No sufficiently strong anomaly or label-conflict "
                "evidence was detected."
            ]

        output.append({
            "record_id": record_id,

            "indicators": indicators,

            "suspiciousness_score": round(
                float(score),
                6,
            ),

            "explanation": explanation,

            "review_status": status,
        })

    return output
