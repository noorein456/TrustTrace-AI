
"""Tests for the Member 4 model impact comparison engine."""

import pandas as pd
import pytest

from ..services.model_comparison import compare_model_impact


@pytest.fixture
def sample_datasets():
    """Create small reproducible datasets for testing."""

    clean_train = pd.DataFrame({
        "age": [20, 22, 25, 28, 35, 38, 42, 45,
                21, 24, 30, 33, 40, 43, 48, 50],
        "income": [20000, 22000, 25000, 28000,
                   35000, 38000, 42000, 45000,
                   21000, 24000, 30000, 33000,
                   40000, 43000, 48000, 50000],
        "category": ["A", "A", "A", "A", "B", "B", "B", "B",
                     "A", "A", "A", "A", "B", "B", "B", "B"],
        "target": [0, 0, 0, 0, 1, 1, 1, 1,
                   0, 0, 0, 0, 1, 1, 1, 1],
    })

    manipulated_train = clean_train.copy()

    # Simulate label manipulation in a portion of training records.
    manipulated_train.loc[[0, 1, 4, 5], "target"] = [1, 1, 0, 0]

    test_data = pd.DataFrame({
        "age": [23, 27, 36, 44, 26, 32, 39, 47],
        "income": [23000, 27000, 36000, 44000,
                   26000, 32000, 39000, 47000],
        "category": ["A", "A", "B", "B", "A", "A", "B", "B"],
        "target": [0, 0, 1, 1, 0, 0, 1, 1],
    })

    return clean_train, manipulated_train, test_data


def test_comparison_returns_both_models(sample_datasets):
    clean, manipulated, test = sample_datasets

    result = compare_model_impact(
        clean_train_df=clean,
        manipulated_train_df=manipulated,
        test_df=test,
        target_column="target",
    )

    assert "logistic_regression" in result["models"]
    assert "random_forest" in result["models"]


def test_comparison_returns_all_metrics(sample_datasets):
    clean, manipulated, test = sample_datasets

    result = compare_model_impact(
        clean_train_df=clean,
        manipulated_train_df=manipulated,
        test_df=test,
        target_column="target",
    )

    required_metrics = {
        "accuracy",
        "precision",
        "recall",
        "f1_score",
        "confusion_matrix",
    }

    for model_result in result["models"].values():
        assert required_metrics.issubset(
            model_result["clean_model"].keys()
        )
        assert required_metrics.issubset(
            model_result["manipulated_model"].keys()
        )
        assert "impact" in model_result


def test_metrics_are_within_valid_range(sample_datasets):
    clean, manipulated, test = sample_datasets

    result = compare_model_impact(
        clean_train_df=clean,
        manipulated_train_df=manipulated,
        test_df=test,
        target_column="target",
    )

    for model_result in result["models"].values():
        for version in ("clean_model", "manipulated_model"):
            metrics = model_result[version]

            for metric in ("accuracy", "precision", "recall", "f1_score"):
                assert 0.0 <= metrics[metric] <= 1.0


def test_uses_same_untouched_test_dataset(sample_datasets):
    clean, manipulated, test = sample_datasets

    result = compare_model_impact(
        clean_train_df=clean,
        manipulated_train_df=manipulated,
        test_df=test,
        target_column="target",
    )

    assert result["evaluation_method"] == (
        "same_untouched_test_dataset"
    )
    assert result["test_samples"] == len(test)


def test_missing_target_column_raises_error(sample_datasets):
    clean, manipulated, test = sample_datasets

    with pytest.raises(ValueError, match="Target column"):
        compare_model_impact(
            clean_train_df=clean.drop(columns=["target"]),
            manipulated_train_df=manipulated,
            test_df=test,
            target_column="target",
        )


def test_empty_dataset_raises_error(sample_datasets):
    clean, manipulated, test = sample_datasets

    with pytest.raises(ValueError, match="cannot be empty"):
        compare_model_impact(
            clean_train_df=pd.DataFrame(),
            manipulated_train_df=manipulated,
            test_df=test,
            target_column="target",
        )
