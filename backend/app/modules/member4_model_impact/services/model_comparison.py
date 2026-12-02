
"""
Member 4: Model Impact Comparison

Trains Logistic Regression and Random Forest models on:
1. Clean training data
2. Manipulated training data

Both models are evaluated against the same untouched test dataset.
"""

from typing import Any

import pandas as pd

from sklearn.compose import ColumnTransformer
from sklearn.ensemble import RandomForestClassifier
from sklearn.impute import SimpleImputer
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import (
    accuracy_score,
    confusion_matrix,
    precision_score,
    recall_score,
    f1_score,
)
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import OneHotEncoder, StandardScaler


def _build_preprocessor(X: pd.DataFrame) -> ColumnTransformer:
    """Build preprocessing steps using training data columns."""

    numeric_columns = X.select_dtypes(include="number").columns.tolist()
    categorical_columns = [
        column for column in X.columns
        if column not in numeric_columns
    ]

    transformers = []

    if numeric_columns:
        numeric_pipeline = Pipeline(
            steps=[
                ("imputer", SimpleImputer(strategy="median")),
                ("scaler", StandardScaler()),
            ]
        )
        transformers.append(
            ("numeric", numeric_pipeline, numeric_columns)
        )

    if categorical_columns:
        categorical_pipeline = Pipeline(
            steps=[
                ("imputer", SimpleImputer(strategy="most_frequent")),
                ("encoder", OneHotEncoder(handle_unknown="ignore")),
            ]
        )
        transformers.append(
            ("categorical", categorical_pipeline, categorical_columns)
        )

    if not transformers:
        raise ValueError("The dataset must contain at least one feature.")

    return ColumnTransformer(transformers=transformers)


def _evaluate_model(
    model: Pipeline,
    X_test: pd.DataFrame,
    y_test: pd.Series,
    classes: list,
) -> dict[str, Any]:
    """Calculate classification performance metrics."""

    predictions = model.predict(X_test)

    return {
        "accuracy": float(accuracy_score(y_test, predictions)),
        "precision": float(
            precision_score(
                y_test, predictions, average="weighted", zero_division=0
            )
        ),
        "recall": float(
            recall_score(
                y_test, predictions, average="weighted", zero_division=0
            )
        ),
        "f1_score": float(
            f1_score(
                y_test, predictions, average="weighted", zero_division=0
            )
        ),
        "confusion_matrix": confusion_matrix(
            y_test, predictions, labels=classes
        ).tolist(),
    }


def compare_model_impact(
    clean_train_df: pd.DataFrame,
    manipulated_train_df: pd.DataFrame,
    test_df: pd.DataFrame,
    target_column: str,
) -> dict[str, Any]:
    """
    Compare models trained on clean and manipulated datasets.

    Parameters:
        clean_train_df: Training data without manipulation.
        manipulated_train_df: Training data after manipulation.
        test_df: Shared, untouched test dataset.
        target_column: Name of the classification target column.

    Returns:
        Dictionary containing metrics and performance differences.
    """

    datasets = {
        "clean_train_df": clean_train_df,
        "manipulated_train_df": manipulated_train_df,
        "test_df": test_df,
    }

    for name, dataframe in datasets.items():
        if not isinstance(dataframe, pd.DataFrame):
            raise TypeError(f"{name} must be a pandas DataFrame.")

        if dataframe.empty:
            raise ValueError(f"{name} cannot be empty.")

        if target_column not in dataframe.columns:
            raise ValueError(
                f"Target column '{target_column}' is missing from {name}."
            )

        if dataframe[target_column].isna().any():
            raise ValueError(
                f"Target column contains missing values in {name}."
            )

    feature_columns = [
        column for column in clean_train_df.columns
        if column != target_column
    ]

    if not feature_columns:
        raise ValueError("No feature columns were provided.")

    if (
        set(manipulated_train_df.columns) != set(clean_train_df.columns)
        or set(test_df.columns) != set(clean_train_df.columns)
    ):
        raise ValueError(
            "Clean, manipulated and test datasets must have the same columns."
        )

    # Keep feature order consistent across all datasets.
    X_clean = clean_train_df[feature_columns].copy()
    y_clean = clean_train_df[target_column].copy()

    X_manipulated = manipulated_train_df[feature_columns].copy()
    y_manipulated = manipulated_train_df[target_column].copy()

    X_test = test_df[feature_columns].copy()
    y_test = test_df[target_column].copy()

    # Both training datasets must support every test class.
    test_classes = set(y_test.unique())

    if not test_classes.issubset(set(y_clean.unique())):
        raise ValueError(
            "Clean training data does not contain every test target class."
        )

    if not test_classes.issubset(set(y_manipulated.unique())):
        raise ValueError(
            "Manipulated training data does not contain every test target class."
        )

    classes = sorted(y_test.unique().tolist(), key=str)

    model_definitions = {
        "logistic_regression": LogisticRegression(
            max_iter=1000,
            random_state=42,
        ),
        "random_forest": RandomForestClassifier(
            n_estimators=200,
            random_state=42,
            n_jobs=-1,
        ),
    }

    results = {}

    for model_name, estimator in model_definitions.items():

        # Train using clean data.
        clean_model = Pipeline(
            steps=[
                ("preprocessor", _build_preprocessor(X_clean)),
                ("classifier", estimator),
            ]
        )
        clean_model.fit(X_clean, y_clean)

        # Train a separate model using manipulated data.
        manipulated_estimator = (
            LogisticRegression(max_iter=1000, random_state=42)
            if model_name == "logistic_regression"
            else RandomForestClassifier(
                n_estimators=200,
                random_state=42,
                n_jobs=-1,
            )
        )

        manipulated_model = Pipeline(
            steps=[
                ("preprocessor", _build_preprocessor(X_manipulated)),
                ("classifier", manipulated_estimator),
            ]
        )
        manipulated_model.fit(X_manipulated, y_manipulated)

        clean_metrics = _evaluate_model(
            clean_model, X_test, y_test, classes
        )

        manipulated_metrics = _evaluate_model(
            manipulated_model, X_test, y_test, classes
        )

        # Positive delta means the metric increased after manipulation.
        impact = {
            metric: round(
                manipulated_metrics[metric] - clean_metrics[metric], 6
            )
            for metric in ("accuracy", "precision", "recall", "f1_score")
        }

        results[model_name] = {
            "clean_model": clean_metrics,
            "manipulated_model": manipulated_metrics,
            "impact": impact,
        }

    return {
        "target_column": target_column,
        "test_samples": int(len(test_df)),
        "clean_training_samples": int(len(clean_train_df)),
        "manipulated_training_samples": int(len(manipulated_train_df)),
        "evaluation_method": "same_untouched_test_dataset",
        "classes": [str(value) for value in classes],
        "models": results,
    }
