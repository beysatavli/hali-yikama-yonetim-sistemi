import logging

from fastapi.testclient import TestClient

from app.main import app


client = TestClient(app)


def test_health_check():
    response = client.get("/api/health")

    assert response.status_code == 200
    assert response.json() == {
        "status": "ok",
        "message": "Backend çalışıyor",
    }


def test_request_log_uses_route_template_instead_of_user_input(caplog):
    with caplog.at_level(logging.INFO, logger="uvicorn.error.api"):
        response = client.get("/api/carpets/946789?proof=private-value")

    assert response.status_code == 401
    assert "method=GET route=/api/carpets/{carpet_id} status=401" in caplog.text
    assert "946789" not in caplog.text
    assert "private-value" not in caplog.text
