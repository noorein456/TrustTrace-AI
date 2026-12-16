
import pandas as pd

from backend.app.modules.member1_dataset.insights import (
    build_dataset_insights,
)
from backend.app.modules.member3_detection.detector import (
    DetectionConfig,
    detect_records,
)


def test_dataset_insights_explain_values_and_suggestions():
    frame = pd.DataFrame({
        "age": [21, 25, 31, 31],
        "annual_income": [25000, 32000, None, None],
        "city": ["Bengaluru", "Mysuru", "Bengaluru", "Bengaluru"],
        "outcome": ["A", "A", "B", "B"],
    })

    result = build_dataset_insights(frame, "outcome")

    assert any(
        "4 records" in item
        for item in result["dataset_summary"]
    )
    assert any(
        "annual_income" in item and "missing" in item
        for item in result["dataset_summary"]
    )
    assert result["improvement_suggestions"]


def test_clean_regular_dataset_is_not_flagged_by_default():
    frame = pd.DataFrame({
        "record_id": range(40),
        "feature_a": [float(i) for i in range(40)],
        "feature_b": [float(i * 2 + 3) for i in range(40)],
        "target": ["class_a"] * 20 + ["class_b"] * 20,
    })

    results = detect_records(
        frame,
        label_column="target",
        config=DetectionConfig(),
    )

    assert all(
        item["review_status"] == "not_flagged"
        for item in results
    )


def test_missingness_alone_does_not_flag_a_record():
    frame = pd.DataFrame({
        "record_id": range(12),
        "feature_a": list(range(1, 13)),
        "feature_b": [None, 2, 3, 4, 5, 6, 7, 8, 9, 10, 11, 12],
    })

    results = detect_records(frame, config=DetectionConfig())

    assert results[0]["review_status"] == "not_flagged"


def test_clean_numeric_dataset_without_target_is_not_flagged():
    frame = pd.DataFrame({
        "record_id": range(40),
        "feature_a": [float(i) for i in range(40)],
        "feature_b": [float(i * 2 + 3) for i in range(40)],
    })

    results = detect_records(frame, config=DetectionConfig())

    assert all(
        item["review_status"] == "not_flagged"
        for item in results
    )


def test_extreme_multi_feature_record_is_flagged_with_explanation():
    frame = pd.DataFrame({
        "record_id": range(40),
        "feature_a": [float(i) for i in range(40)],
        "feature_b": [float(i * 2 + 3) for i in range(40)],
    })

    frame.loc[39, ["feature_a", "feature_b"]] = [
        100000.0,
        200000.0,
    ]

    results = detect_records(frame, config=DetectionConfig())

    flagged = [
        item for item in results
        if item["review_status"] == "review_required"
    ]

    assert any(item["record_id"] == "39" for item in flagged)

    assert all(
        isinstance(item["explanation"], str)
        and item["explanation"]
        for item in flagged
    )
