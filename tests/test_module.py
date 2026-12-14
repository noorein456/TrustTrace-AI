from pathlib import Path
import pandas as pd
import pytest
from fastapi.testclient import TestClient

from backend.app.modules.member3_detection.detector import (
    DetectionConfig,
    detect_records,
)
from backend.app.modules.member3_detection.simulations import simulate_attack
from backend.app.main import app

DATA = Path(__file__).parents[1] / "data" / "sample_dataset.csv"

def test_detection_returns_expected_structure_and_preserves_input():
    frame = pd.read_csv(DATA)
    original = frame.copy(deep=True)
    results = detect_records(frame)
    assert len(results) == len(frame)
    assert frame.equals(original)
    assert {"record_id", "indicators", "suspiciousness_score", "explanation", "review_status"} <= results[0].keys()
    assert all(0 <= r["suspiciousness_score"] <= 1 for r in results)
    assert {r["review_status"] for r in results} <= {"review_required", "not_flagged"}

def test_attack_simulations_return_copies_and_injection_adds_records():
    frame = pd.read_csv(DATA)
    original = frame.copy(deep=True)
    flipped = simulate_attack(frame, "label_flipping", fraction=0.2)
    changed = simulate_attack(frame, "feature_manipulation", fraction=0.2)
    injected = simulate_attack(frame, "data_injection", fraction=0.2)
    assert frame.equals(original)
    assert flipped is not frame and changed is not frame and injected is not frame
    assert len(injected) > len(frame)
    assert not changed.equals(frame)

def test_bad_config_and_empty_data_raise_clear_errors():
    with pytest.raises(ValueError): DetectionConfig(weight_anomaly=2).validate()
    with pytest.raises(ValueError): detect_records(pd.DataFrame())

def test_detection_api_and_unknown_dataset():
    client = TestClient(app)
    response = client.post("/api/datasets/sample_dataset/detect", json={})
    assert response.status_code == 200
    assert response.json()["record_count"] == 28
    assert response.json()["scoring"]["threshold"] == 0.60
    assert client.post("/api/datasets/does_not_exist/detect", json={}).status_code == 404

def test_api_simulation_is_optional_copy():
    client = TestClient(app)
    response = client.post("/api/datasets/sample_dataset/detect", json={"attack_simulation":"data_injection", "attack_fraction":0.1})
    assert response.status_code == 200
    assert response.json()["record_count"] > 28
