
"""Plain-language dataset profiling and data-quality recommendations."""

from __future__ import annotations

import pandas as pd
import numpy as np


def build_dataset_insights(
    df: pd.DataFrame,
    target_column: str | None = None
) -> dict:
    rows, columns = df.shape
    bullets = []
    suggestions = []

    if rows == 0 or columns == 0:
        return {
            "dataset_summary": [
                "The uploaded file does not contain usable tabular records."
            ],
            "improvement_suggestions": [
                "Check that the CSV contains a header row and at least one data row."
            ],
        }

    bullets.append(
        f"This file contains {rows:,} records across {columns} fields. "
        "Each row represents one recorded observation, and each column "
        "describes an attribute of that observation."
    )

    # Describe the available fields without inventing domain context.
    names = [
        str(c).replace("_", " ").replace("-", " ").strip()
        for c in df.columns
    ]
    name_text = ", ".join(names[:8])

    if len(names) > 8:
        name_text += f", and {len(names) - 8} other fields"

    bullets.append(
        f"The available fields describe: {name_text}. "
        "The dataset's exact real-world meaning should be confirmed "
        "from its source or data dictionary."
    )

    numeric = df.select_dtypes(include=[np.number])
    categorical = df.select_dtypes(exclude=[np.number])

    if len(numeric.columns):
        meaningful = []

        for col in numeric.columns[:3]:
            series = pd.to_numeric(
                df[col], errors="coerce"
            ).dropna()

            if len(series):
                meaningful.append(
                    f"{col} ranges from {series.min():g} "
                    f"to {series.max():g} "
                    f"(median {series.median():g})"
                )

        if meaningful:
            bullets.append(
                "Numeric patterns: " + "; ".join(meaningful) + "."
            )

    if len(categorical.columns):
        descriptions = []

        for col in categorical.columns[:3]:
            counts = (
                df[col].astype("string")
                .value_counts(dropna=True)
            )

            if len(counts):
                descriptions.append(
                    f"{col} is most commonly "
                    f"'{str(counts.index[0])}' "
                    f"({int(counts.iloc[0]):,} records)"
                )

        if descriptions:
            bullets.append(
                "Category patterns: "
                + "; ".join(descriptions) + "."
            )

    missing = df.isna().sum()
    missing_total = int(missing.sum())
    cells = rows * columns

    if missing_total:
        affected = [
            f"{col} ({int(count)} missing)"
            for col, count in
            missing[missing > 0].sort_values(
                ascending=False
            ).head(4).items()
        ]

        bullets.append(
            f"Data completeness: {missing_total:,} of "
            f"{cells:,} cells ({missing_total / cells:.1%}) "
            "are empty. Most affected fields: "
            + ", ".join(affected) + "."
        )

        suggestions.append(
            "Review missing values in the fields listed above; "
            "decide whether to collect the values, impute them, "
            "or mark them as unknown based on the field's meaning."
        )
    else:
        bullets.append(
            "Data completeness: no empty cells were found "
            "in the uploaded CSV."
        )

    duplicates = int(df.duplicated().sum())

    if duplicates:
        bullets.append(
            f"Repeated data: {duplicates:,} fully duplicated "
            "rows were found."
        )

        suggestions.append(
            "Check repeated rows against the source system before "
            "removing them; identical rows can sometimes represent "
            "legitimate repeated events."
        )
    else:
        bullets.append(
            "Repeated data: no fully identical rows were found."
        )

    if target_column and target_column in df.columns:
        counts = df[target_column].value_counts(dropna=False)

        if len(counts):
            distribution = ", ".join(
                f"{str(label)}: {int(count):,}"
                for label, count in counts.head(6).items()
            )

            bullets.append(
                f"The selected outcome/target field is "
                f"'{target_column}'. Its observed value "
                f"distribution is {distribution}."
            )

            if len(counts) > 1 and counts.min() / counts.max() < 0.25:
                suggestions.append(
                    f"The target field '{target_column}' is imbalanced. "
                    "Consider stratified evaluation and class-sensitive "
                    "metrics rather than accuracy alone."
                )
    else:
        bullets.append(
            "No target/outcome field was selected, so this summary "
            "describes the records but does not interpret a "
            "prediction target."
        )

        suggestions.append(
            "If the dataset is intended for supervised machine learning, "
            "identify the outcome column and confirm that it is not "
            "duplicated or derived from future information."
        )

    constant = [
        str(c) for c in df.columns
        if df[c].nunique(dropna=False) <= 1
    ]

    if constant:
        suggestions.append(
            "Review constant fields with no variation ("
            + ", ".join(constant[:5])
            + "); they may add little analytical value."
        )

    high_cardinality = [
        str(c) for c in categorical.columns
        if df[c].nunique(dropna=True) > max(50, int(rows * 0.5))
    ]

    if high_cardinality:
        suggestions.append(
            "Review high-cardinality text fields ("
            + ", ".join(high_cardinality[:4])
            + "); standardise inconsistent spellings or extract "
            "meaningful categories where appropriate."
        )

    if not suggestions:
        suggestions.append(
            "The basic profile looks consistent. Before modelling, "
            "verify field definitions, units, collection period, "
            "duplicate policy, and whether the data represents "
            "the population you intend to study."
        )

    return {
        "dataset_summary": bullets,
        "improvement_suggestions": suggestions,
    }
