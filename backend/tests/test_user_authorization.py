
from fastapi.testclient import TestClient

from app.main import app
from app.auth.jwt import create_access_token
from fastapi import HTTPException
from fastapi.security import HTTPAuthorizationCredentials
from app.auth.dependencies import require_role


client = TestClient(app)


def test_user_list_requires_authentication():
    response = client.get("/api/users/")

    assert response.status_code == 401


def test_customer_cannot_access_user_list():
    token = create_access_token({
        "user_id": 123,
        "role": "customer",
    })

    response = client.get(
        "/api/users/",
        headers={"Authorization": f"Bearer {token}"},
    )

    assert response.status_code == 403


def test_admin_passes_role_check():
    token = create_access_token({
        "user_id": 1,
        "role": "admin",
    })

    credentials = HTTPAuthorizationCredentials(
        scheme="Bearer",
        credentials=token,
    )

    checker = require_role("admin")
    payload = checker(credentials)

    assert payload["role"] == "admin"
