
import pytest

from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from backend.app.main import app
from backend.app.database.connection import Base, get_db
from backend.app.modules.member4_model_impact.models import ModelImpactReport


# Use a separate temporary SQLite database for testing.
test_engine = create_engine(
    "sqlite://",
    connect_args={"check_same_thread": False},
    poolclass=StaticPool,
)

TestingSessionLocal = sessionmaker(
    autocommit=False,
    autoflush=False,
    bind=test_engine,
)

Base.metadata.create_all(bind=test_engine)


def override_get_db():
    db = TestingSessionLocal()
    try:
        yield db
    finally:
        db.close()


app.dependency_overrides[get_db] = override_get_db


@pytest.fixture
def client():
    with TestingSessionLocal() as db:
        db.query(ModelImpactReport).delete()
        db.commit()

    return TestClient(app)


@pytest.fixture(scope="session", autouse=True)
def cleanup_database():
    yield
    Base.metadata.drop_all(bind=test_engine)
    test_engine.dispose()
    app.dependency_overrides.clear()


SAMPLE_REQUEST = {
    "clean_train_data": [
        {"feature1": 1, "feature2": 2, "label": 0},
        {"feature1": 2, "feature2": 3, "label": 0},
        {"feature1": 3, "feature2": 2, "label": 0},
        {"feature1": 2, "feature2": 4, "label": 0},
        {"feature1": 7, "feature2": 8, "label": 1},
        {"feature1": 8, "feature2": 7, "label": 1},
        {"feature1": 9, "feature2": 8, "label": 1},
        {"feature1": 8, "feature2": 9, "label": 1},
    ],
    "manipulated_train_data": [
        {"feature1": 1, "feature2": 2, "label": 0},
        {"feature1": 2, "feature2": 3, "label": 0},
        {"feature1": 3, "feature2": 2, "label": 1},
        {"feature1": 2, "feature2": 4, "label": 0},
        {"feature1": 7, "feature2": 8, "label": 1},
        {"feature1": 8, "feature2": 7, "label": 0},
        {"feature1": 9, "feature2": 8, "label": 1},
        {"feature1": 8, "feature2": 9, "label": 1},
    ],
    "test_data": [
        {"feature1": 1, "feature2": 3, "label": 0},
        {"feature1": 3, "feature2": 3, "label": 0},
        {"feature1": 7, "feature2": 7, "label": 1},
        {"feature1": 9, "feature2": 9, "label": 1},
    ],
    "target_column": "label",
}


def test_compare_endpoint_saves_report(client):
    response = client.post(
        "/model-impact/compare",
        json=SAMPLE_REQUEST,
    )

    assert response.status_code == 200
    assert response.json()["target_column"] == "label"

    reports_response = client.get("/model-impact/reports")

    assert reports_response.status_code == 200

    reports = reports_response.json()

    assert len(reports) == 1
    assert reports[0]["target_column"] == "label"
    assert "models" in reports[0]["report_data"]


def test_reports_endpoint_returns_empty_list(client):
    response = client.get("/model-impact/reports")

    assert response.status_code == 200
    assert response.json() == []


def test_compare_endpoint_rejects_invalid_request(client):
    response = client.post(
        "/model-impact/compare",
        json={"target_column": "label"},
    )

    assert response.status_code == 422
