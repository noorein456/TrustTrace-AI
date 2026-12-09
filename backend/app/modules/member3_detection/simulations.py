"""Controlled attacks for evaluating detectors. Inputs are always copied."""
from __future__ import annotations
import pandas as pd
import numpy as np


def simulate_attack(data: pd.DataFrame, attack: str, *, fraction: float = 0.1,
                    label_column: str = "label", random_state: int = 7) -> pd.DataFrame:
    """Return an attacked copy; the original DataFrame is never mutated."""
    if not 0 < fraction <= 1:
        raise ValueError("fraction must be in (0, 1]")
    if data.empty:
        raise ValueError("cannot attack an empty dataset")
    result = data.copy(deep=True)
    rng = np.random.default_rng(random_state)
    count = max(1, int(round(len(result) * fraction)))
    chosen = rng.choice(result.index.to_numpy(), size=min(count, len(result)), replace=False)
    if attack == "label_flipping":
        if label_column not in result.columns:
            raise ValueError(f"label column not found: {label_column}")
        labels = result[label_column].dropna().unique().tolist()
        if len(labels) < 2:
            raise ValueError("label flipping requires at least two distinct non-null labels")
        for index in chosen:
            current = result.at[index, label_column]
            alternatives = [value for value in labels if value != current]
            result.at[index, label_column] = rng.choice(alternatives)
    elif attack == "feature_manipulation":
        columns = [c for c in result.select_dtypes(include="number").columns if c != label_column]
        if not columns:
            raise ValueError("feature manipulation requires a numeric feature")
        column = columns[0]
        values = pd.to_numeric(result[column], errors="coerce")
        scale = float(values.std())
        if not np.isfinite(scale) or scale == 0: scale = 1.0
        result.loc[chosen, column] = values.loc[chosen] + 10.0 * scale
    elif attack == "data_injection":
        # Clone sampled records, then perturb a numeric feature; retain unique IDs.
        injected = result.loc[chosen].copy(deep=True)
        id_column = "record_id" if "record_id" in result.columns else None
        if id_column:
            existing = set(result[id_column].astype(str))
            injected[id_column] = [f"injected_{random_state}_{i}" for i in range(len(injected))]
            while any(str(x) in existing for x in injected[id_column]):
                injected[id_column] = [f"copy_{x}" for x in injected[id_column]]
        feature_columns = [c for c in result.select_dtypes(include="number").columns if c != label_column]
        if feature_columns:
            col = feature_columns[0]
            vals = pd.to_numeric(result[col], errors="coerce")
            scale = float(vals.std())
            if not np.isfinite(scale) or scale == 0: scale = 1.0
            injected[col] = pd.to_numeric(injected[col], errors="coerce") + 10.0 * scale
        result = pd.concat([result, injected], ignore_index=True)
    else:
        raise ValueError("attack must be label_flipping, feature_manipulation, or data_injection")
    return result
