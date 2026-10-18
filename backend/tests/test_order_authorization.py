from unittest.mock import patch

from fastapi.testclient import TestClient

from app.auth.jwt import create_access_token
from app.main import app


client = TestClient(app)


def auth_headers(user_id: int, role: str = "customer") -> dict:
    token = create_access_token({
        "user_id": user_id,
        "role": role,
    })
    return {"Authorization": f"Bearer {token}"}


def test_order_creation_requires_authentication():
    response = client.post(
        "/api/orders/",
        json={
            "vendor_id": 1,
            "pickup_address": "İstanbul, Kadıköy",
        },
    )

    assert response.status_code == 401


def test_order_creation_rejects_client_supplied_customer_id():
    response = client.post(
        "/api/orders/",
        headers=auth_headers(123),
        json={
            "customer_id": 456,
            "vendor_id": 1,
            "pickup_address": "İstanbul, Kadıköy",
        },
    )

    assert response.status_code == 422


def test_customer_cannot_access_another_customers_order():
    from unittest.mock import MagicMock

    order = MagicMock()
    order.customer_id = 456

    with patch(
        "app.routes.orders.OrderRepository.get_by_id",
        return_value=order,
    ):
        response = client.get(
            "/api/orders/999",
            headers=auth_headers(123),
        )

    assert response.status_code == 404


def test_customer_cannot_access_vendor_order_list():
    response = client.get(
        "/api/orders/vendor/1",
        headers=auth_headers(123, "customer"),
    )

    assert response.status_code == 403


def test_customer_cannot_update_order_status():
    response = client.patch(
        "/api/orders/1/status?new_status=PICKUP_SCHEDULED",
        headers=auth_headers(123, "customer"),
    )

    assert response.status_code == 403

def test_vendor_cannot_approve_order_price():
    response = client.post(
        "/api/orders/1/approve-price",
        headers=auth_headers(456, "vendor"),
    )

    assert response.status_code == 403


def test_price_approval_requires_authentication():
    response = client.post("/api/orders/1/approve-price")

    assert response.status_code == 401

def test_customer_cannot_approve_another_customers_order():
    from unittest.mock import MagicMock

    order = MagicMock()
    order.customer_id = 456

    with patch(
        "app.routes.orders.OrderRepository.get_by_id",
        return_value=order,
    ):
        response = client.post(
            "/api/orders/999/approve-price",
            headers=auth_headers(123),
        )

    assert response.status_code == 404
