from decimal import Decimal

import pytest
from fastapi.testclient import TestClient
from pydantic import ValidationError

from app.auth.jwt import create_access_token
from app.main import app
from app.schemas.inspection import InspectionCreate


def test_inspection_dimensions_must_be_positive_and_finite():
    with pytest.raises(ValidationError):
        InspectionCreate.model_validate({
            "carpet_type_id": 1,
            "length_m": 0,
            "width_m": 3,
            "has_stains": False,
        })

    with pytest.raises(ValidationError):
        InspectionCreate.model_validate({
            "carpet_type_id": 1,
            "length_m": Decimal("NaN"),
            "width_m": 3,
            "has_stains": False,
        })


def test_inspection_endpoint_requires_vendor_owner():
    client = TestClient(app)
    customer_token = create_access_token({"user_id": 1, "roles": ["customer"]})

    assert client.post(
        "/api/inspections/order-item/1",
        json={"carpet_type_id": 1, "length_m": 2, "width_m": 3, "has_stains": False},
    ).status_code == 401
    assert client.post(
        "/api/inspections/order-item/1",
        headers={"Authorization": f"Bearer {customer_token}"},
        json={"carpet_type_id": 1, "length_m": 2, "width_m": 3, "has_stains": False},
    ).status_code == 403
