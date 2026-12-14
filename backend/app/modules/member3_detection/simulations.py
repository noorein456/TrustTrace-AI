
"""Controlled attacks for evaluating detectors. Inputs are always copied."""
from __future__ import annotations

import numpy as np
import pandas as pd


def simulate_attack(
    data: pd.DataFrame,
    attack: str,
    *,
    fraction: float = 0.1,
    label_column: str = "label",
    random_state: int = 7,
) -> pd.DataFrame:
    """Return an attacked copy without modifying the original dataset."""

    if not 0 < fraction <= 1:
        raise ValueError("fraction must be between 0 and 1")

    if data.empty:
        raise ValueError("Cannot simulate an attack on an empty dataset")

    result = data.copy(deep=True)
    rng = np.random.default_rng(random_state)

    count = max(1, int(round(len(result) * fraction)))
    chosen = rng.choice(
        result.index.to_numpy(),
        size=min(count, len(result)),
        replace=False,
    )

    # Select actual numeric features, excluding IDs and generated indicators.
    numeric_features = [
        column
        for column in result.select_dtypes(include="number").columns
        if column != label_column
        and column != "record_id"
        and not str(column).startswith("missing__")
    ]

    if attack == "label_flipping":

        if label_column not in result.columns:
            raise ValueError(
                "Label flipping requires a target column. "
                "Upload a dataset with a target column to use this simulation."
            )

        # Convert to object so categorical/string labels can be changed safely.
        result[label_column] = result[label_column].astype(object)

        labels = result[label_column].dropna().unique().tolist()

        if len(labels) < 2:
            raise ValueError(
                "Label flipping requires at least two distinct non-null labels."
            )

        for index in chosen:
            current = result.at[index, label_column]
            alternatives = [value for value in labels if value != current]

            if alternatives:
                result.at[index, label_column] = rng.choice(alternatives)

    elif attack == "feature_manipulation":

        if not numeric_features:
            raise ValueError(
                "Feature manipulation requires at least one numeric feature."
            )

        column = numeric_features[0]

        # Convert the entire column to float before assigning decimal values.
        result[column] = pd.to_numeric(
            result[column], errors="coerce"
        ).astype(float)

        scale = float(result[column].std())

        if not np.isfinite(scale) or scale == 0:
            scale = 1.0

        result.loc[chosen, column] = (
            result.loc[chosen, column] + 10.0 * scale
        )

    elif attack == "data_injection":

        injected = result.loc[chosen].copy(deep=True)

        # Give injected records unique IDs without changing original IDs.
        if "record_id" in result.columns:
            existing_ids = set(result["record_id"].astype(str))

            new_ids = []
            for i in range(len(injected)):
                candidate = f"injected_{random_state}_{i}"

                while candidate in existing_ids:
                    candidate = f"copy_{candidate}"

                new_ids.append(candidate)
                existing_ids.add(candidate)

            injected["record_id"] = new_ids

        if numeric_features:
            column = numeric_features[0]

            scale = float(
                pd.to_numeric(result[column], errors="coerce").std()
            )

            if not np.isfinite(scale) or scale == 0:
                scale = 1.0

            injected[column] = (
                pd.to_numeric(injected[column], errors="coerce").astype(float)
                + 10.0 * scale
            )

        result = pd.concat(
            [result, injected],
            ignore_index=True,
        )

    else:
        raise ValueError(
            "Attack must be label_flipping, feature_manipulation, "
            "or data_injection."
        )

    return result
