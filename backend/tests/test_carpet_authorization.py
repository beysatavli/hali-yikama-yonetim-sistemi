from unittest.mock import patch

import pytest
from fastapi.testclient import TestClient

from app.auth.jwt import create_access_token
from app.main import app


client = TestClient(app)


@pytest.fixture(autouse=True)
def active_customer():
    with patch("app.auth.dependencies.require_active_customer"):
        yield


def customer_headers(user_id: int) -> dict:
    token = create_access_token({
        "user_id": user_id,
        "roles": ["customer"],
    })
    return {"Authorization": f"Bearer {token}"}


def test_carpet_list_requires_authentication():
    response = client.get("/api/carpets/customer/123")

    assert response.status_code == 401


def test_customer_cannot_list_another_customers_carpets():
    response = client.get(
        "/api/carpets/customer/456",
        headers=customer_headers(123),
    )

    assert response.status_code == 404


def test_carpet_creation_rejects_client_supplied_customer_id():
    response = client.post(
        "/api/carpets/",
        headers=customer_headers(123),
        json={
            "customer_id": 456,
            "name": "Test Halısı",
            "carpet_type_id": 1,
            "length_m": 2,
            "width_m": 3,
        },
    )

    assert response.status_code == 422


def test_customer_cannot_access_another_customers_carpet():
    with patch(
        "app.routes.carpet.CarpetService.get_carpet_by_id",
        return_value=None,
    ):
        response = client.get(
            "/api/carpets/789",
            headers=customer_headers(123),
        )

    assert response.status_code == 404
