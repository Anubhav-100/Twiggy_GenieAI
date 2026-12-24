from fastapi.testclient import TestClient

from backend.app.main import app, create_app


def test_app_startup() -> None:
    """Verify the FastAPI application factory initializes with expected metadata."""
    test_app = create_app()
    assert test_app.title == "Twiggy Commerce API"
    assert test_app.version == "0.1.0"
    assert "/health" in test_app.openapi()["paths"]


def test_health_check() -> None:
    """Verify GET /health returns 200 OK with expected payload."""
    with TestClient(app) as client:
        response = client.get("/health")

    assert response.status_code == 200
    assert response.json() == {
        "status": "ok",
        "service": "twiggy-commerce-api",
        "env": "development",
    }
