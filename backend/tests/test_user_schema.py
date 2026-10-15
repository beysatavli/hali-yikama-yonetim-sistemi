import pytest
from pydantic import ValidationError

from app.schemas.user import UserCreate


def test_user_registration_rejects_role_field():
    data = {
        "full_name": "Test Kullanıcı",
        "phone_number": "5551234567",
        "password": "test123",
        "role": "admin",
    }

    with pytest.raises(ValidationError):
        UserCreate.model_validate(data)


def test_user_registration_does_not_require_role():
    data = {
        "full_name": "Test Kullanıcı",
        "phone_number": "5551234567",
        "password": "test123",
    }

    user = UserCreate.model_validate(data)

    assert not hasattr(user, "role")
