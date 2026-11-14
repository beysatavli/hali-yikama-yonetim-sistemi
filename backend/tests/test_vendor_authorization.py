
from unittest.mock import patch, MagicMock

from fastapi.testclient import TestClient

from app.main import app
from app.auth.jwt import create_access_token


client = TestClient(app)


def make_token(user_id: int, role: str) -> str:
    return create_access_token({
        "user_id": user_id,
        "roles": [role],
    })


def test_vendor_creation_requires_authentication():
    response = client.post(
        "/api/vendors/",
        json={
            "company_name": "Test Halı",
            "address": "İstanbul, Türkiye",
            "latitude": 41.0,
            "longitude": 29.0,
        },
    )

    assert response.status_code == 401


def test_customer_cannot_create_vendor():
    token = make_token(123, "customer")

    response = client.post(
        "/api/vendors/",
        headers={"Authorization": f"Bearer {token}"},
        json={
            "company_name": "Test Halı",
            "address": "İstanbul, Türkiye",
            "latitude": 41.0,
            "longitude": 29.0,
        },
    )

    assert response.status_code == 403


def test_vendor_creation_rejects_user_id_in_request():
    token = make_token(123, "vendor_owner")

    response = client.post(
        "/api/vendors/",
        headers={"Authorization": f"Bearer {token}"},
        json={
            "owner_user_id": 456,
            "user_id": 456,
            "company_name": "Test Halı",
            "phone_number": "5550000000",
        },
    )

    assert response.status_code == 422


def test_vendor_creation_uses_authenticated_user_id():
    token = make_token(123, "vendor_owner")

    fake_vendor = MagicMock()
    fake_vendor.id = 10
    fake_vendor.owner_user_id = 123
    fake_vendor.company_name = "Test Halı"
    fake_vendor.description = None
    fake_vendor.phone_number = "5550000000"
    fake_vendor.email = None
    fake_vendor.logo_url = None
    fake_vendor.minimum_order_amount = 0
    fake_vendor.estimated_service_days = None
    fake_vendor.commission_rate = 0
    fake_vendor.status = "draft"

    with patch(
        "app.routes.vendor.VendorService.create_vendor",
        return_value=fake_vendor,
    ) as create_vendor:
        response = client.post(
            "/api/vendors/",
            headers={"Authorization": f"Bearer {token}"},
            json={
                "company_name": "Test Halı",
                "phone_number": "5550000000",
            },
        )

    assert response.status_code == 201
    assert response.json()["owner_user_id"] == 123
    assert create_vendor.call_args.args[1] == 123
