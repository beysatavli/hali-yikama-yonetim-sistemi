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


def test_user_registration_rejects_blank_phone():
    data = {
        "full_name": "Test Kullanıcı",
        "phone_number": "   ",
        "password": "test123",
    }

    with pytest.raises(ValidationError):
        UserCreate.model_validate(data)


def test_user_registration_rejects_short_name():
    data = {
        "full_name": "A",
        "phone_number": "5551234567",
        "password": "test123",
    }

    with pytest.raises(ValidationError):
        UserCreate.model_validate(data)


def test_user_registration_rejects_empty_password():
    data = {
        "full_name": "Test Kullanıcı",
        "phone_number": "5551234567",
        "password": "",
    }

    with pytest.raises(ValidationError):
        UserCreate.model_validate(data)


def test_user_registration_rejects_long_phone():
    data = {
        "full_name": "Test Kullanıcı",
        "phone_number": "123456789012345678901",
        "password": "test123",
    }

    with pytest.raises(ValidationError):
        UserCreate.model_validate(data)
