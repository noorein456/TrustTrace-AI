from fastapi import FastAPI
from fastapi.testclient import TestClient

from backend.app.modules.member1_dataset.router import router

app = FastAPI()
app.include_router(router)
client = TestClient(app)
CSV = open("sample_data/sample.csv", "rb").read()


def upload(data=CSV, name="sample.csv", target="bought"):
    return client.post(
        "/api/datasets/upload",
        files={"file": (name, data)},
        data={"target_column": target},
    )


def test_valid_upload():
    r = upload()
    assert r.status_code == 200
    assert "dataset_id" in r.json()


def test_wrong_extension():
    assert upload(name="data.txt").status_code == 400


def test_empty_file():
    assert upload(data=b"").status_code == 400


def test_missing_target_column():
    assert upload(target="nope").status_code == 400


def test_profile_values():
    did = upload().json()["dataset_id"]
    p = client.get(f"/api/datasets/{did}/profile").json()
    assert p["rows"] == 6
    assert p["duplicate_rows"] == 1
    assert p["missing_values"]["income"] == 1


def test_preprocess_creates_copy_and_keeps_original():
    did = upload().json()["dataset_id"]
    r = client.post(f"/api/datasets/{did}/preprocess").json()
    assert r["rows_before"] == 6
    assert r["rows_after"] == 5
    assert r["record_id_column"] == "record_id"
    # original must still have all 6 rows
    p = client.get(f"/api/datasets/{did}/profile").json()
    assert p["rows"] == 6


def test_unknown_dataset_returns_404():
    assert client.get("/api/datasets/doesnotexist/profile").status_code == 404