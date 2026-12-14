
import json

import pandas as pd
import pytest
from fastapi.testclient import TestClient

from backend.app.modules.member3_detection.detector import (
    DetectionConfig,
    detect_records,
)
from backend.app.modules.member3_detection.simulations import simulate_attack
from backend.app.main import app


@pytest.fixture
def sample_frame():
    return pd.DataFrame({
        "record_id": [f"R{i}" for i in range(30)],
        "feature_a": [float(i) for i in range(30)],
        "feature_b": [float(i * 2) for i in range(30)],
        "label": ["Low", "High", "Medium"] * 10,
    })


def test_detection_returns_expected_structure_and_preserves_input(sample_frame):
    original = sample_frame.copy(deep=True)

    results = detect_records(sample_frame)

    assert len(results) == len(sample_frame)
    assert sample_frame.equals(original)

    assert {
        "record_id",
        "indicators",
        "suspiciousness_score",
        "explanation",
        "review_status",
    } <= results[0].keys()

    assert all(
        0 <= record["suspiciousness_score"] <= 1
        for record in results
    )

    assert {
        record["review_status"] for record in results
    } <= {"review_required", "not_flagged"}


def test_attack_simulations_return_copies_and_injection_adds_records(sample_frame):
    original = sample_frame.copy(deep=True)

    flipped = simulate_attack(
        sample_frame,
        "label_flipping",
        fraction=0.2,
        label_column="label",
    )

    changed = simulate_attack(
        sample_frame,
        "feature_manipulation",
        fraction=0.2,
        label_column="label",
    )

    injected = simulate_attack(
        sample_frame,
        "data_injection",
        fraction=0.2,
        label_column="label",
    )

    assert sample_frame.equals(original)
    assert flipped is not sample_frame
    assert changed is not sample_frame
    assert injected is not sample_frame

    assert len(injected) > len(sample_frame)
    assert not changed.equals(sample_frame)


def test_bad_config_and_empty_data_raise_clear_errors():
    with pytest.raises(ValueError):
        DetectionConfig(weight_anomaly=2).validate()

    with pytest.raises(ValueError):
        detect_records(pd.DataFrame())


def test_unknown_dataset_returns_404():
    client = TestClient(app)

    response = client.post(
        "/api/datasets/does_not_exist/detect",
        json={},
    )

    assert response.status_code == 404


def test_detection_api_with_prepared_dataset(
    tmp_path,
    monkeypatch,
    sample_frame,
):
    import backend.app.modules.member3_detection.api as detection_api

    dataset_id = "pytest_dataset"

    original_dir = tmp_path / "original"
    processed_dir = tmp_path / "processed"

    original_dir.mkdir()
    processed_dir.mkdir()

    metadata = {
        "target_column": "label",
    }

    (original_dir / f"{dataset_id}.meta.json").write_text(
        json.dumps(metadata),
        encoding="utf-8",
    )

    sample_frame.to_csv(
        processed_dir / f"{dataset_id}_processed.csv",
        index=False,
    )

    monkeypatch.setattr(
        detection_api,
        "ORIGINAL_DIR",
        original_dir,
    )

    monkeypatch.setattr(
        detection_api,
        "PROCESSED_DIR",
        processed_dir,
    )

    client = TestClient(app)

    response = client.post(
        f"/api/datasets/{dataset_id}/detect",
        json={},
    )

    assert response.status_code == 200
    assert response.json()["dataset_id"] == dataset_id
    assert response.json()["record_count"] == 30
    assert len(response.json()["records"]) == 30


def test_api_simulation_is_optional_copy(
    tmp_path,
    monkeypatch,
    sample_frame,
):
    import backend.app.modules.member3_detection.api as detection_api

    dataset_id = "pytest_simulation"

    original_dir = tmp_path / "original"
    processed_dir = tmp_path / "processed"

    original_dir.mkdir()
    processed_dir.mkdir()

    (original_dir / f"{dataset_id}.meta.json").write_text(
        json.dumps({"target_column": "label"}),
        encoding="utf-8",
    )

    csv_path = processed_dir / f"{dataset_id}_processed.csv"

    sample_frame.to_csv(csv_path, index=False)
    original = pd.read_csv(csv_path)

    monkeypatch.setattr(
        detection_api,
        "ORIGINAL_DIR",
        original_dir,
    )

    monkeypatch.setattr(
        detection_api,
        "PROCESSED_DIR",
        processed_dir,
    )

    client = TestClient(app)

    response = client.post(
        f"/api/datasets/{dataset_id}/detect",
        json={
            "attack_simulation": "data_injection",
            "attack_fraction": 0.1,
        },
    )

    assert response.status_code == 200
    assert response.json()["record_count"] > 30

    # Simulation must not modify the original processed CSV.
    after = pd.read_csv(csv_path)
    pd.testing.assert_frame_equal(original, after)

