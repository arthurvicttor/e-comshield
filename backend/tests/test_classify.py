
import pytest
from fastapi.testclient import TestClient

from app.main import app
from app.security.dependencies import get_current_user
from app.api.routes import classify as classify_routes
from app.services import classifier


def fake_user():
    return "pentest_user_a"


def test_classifier_loads_during_startup():
    with TestClient(app) as client:
        assert classifier.load_classifier.cache_info().currsize == 1

        response = client.get("/health")
        assert response.status_code == 200


def test_startup_fails_when_classifier_is_unavailable(monkeypatch):
    def fail_loading():
        raise classifier.ModelUnavailableError(
            "Arquivo do modelo não encontrado."
        )

    monkeypatch.setattr(
        "app.main.load_classifier",
        fail_loading,
    )

    with pytest.raises(classifier.ModelUnavailableError):
        with TestClient(app):
            pass


def test_classify_requires_auth():
    with TestClient(app) as client:
        response = client.post(
            "/classify",
            json={"text": "Where is my order?"},
        )

    assert response.status_code == 401


def test_classify_rejects_extra_fields():
    app.dependency_overrides[get_current_user] = fake_user

    try:
        with TestClient(app) as client:
            response = client.post(
                "/classify",
                json={
                    "text": "Where is my order?",
                    "is_admin": True,
                },
            )

        assert response.status_code == 422
    finally:
        app.dependency_overrides.clear()


def test_classify_returns_prediction(monkeypatch):
    app.dependency_overrides[get_current_user] = fake_user

    def fake_prediction(text):
        return {
            "intent": "track_order",
            "confidence": 0.96,
            "model_version": "svm_linear",
        }

    monkeypatch.setattr(
        classify_routes,
        "predict_intent",
        fake_prediction,
    )

    try:
        with TestClient(app) as client:
            response = client.post(
                "/classify",
                json={"text": "Where is my order?"},
            )

        assert response.status_code == 200
        assert response.json()["intent"] == "track_order"
        assert response.json()["confidence"] == 0.96
    finally:
        app.dependency_overrides.clear()
