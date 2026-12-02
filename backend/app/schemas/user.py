from typing import Annotated

from pydantic import BaseModel, ConfigDict, Field, StringConstraints, model_validator


PhoneNumber = Annotated[
    str,
    StringConstraints(
        strip_whitespace=True,
        min_length=1,
        max_length=20,
    ),
]

Password = Annotated[
    str,
    StringConstraints(
        min_length=1,
        max_length=128,
    ),
]


class UserCreate(BaseModel):
    model_config = ConfigDict(extra="forbid")

    full_name: str = Field(min_length=2, max_length=100)
    phone_number: PhoneNumber
    email: str | None = Field(default=None, max_length=254)
    password: Password


class UserLogin(BaseModel):
    phone_number: PhoneNumber
    password: Password


class UserProfileUpdate(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)

    full_name: str | None = Field(default=None, min_length=2, max_length=100)
    phone_number: PhoneNumber | None = None
    email: str | None = Field(default=None, max_length=254, pattern=r"^[^\s@]+@[^\s@]+$")

    @model_validator(mode="after")
    def required_fields_cannot_be_cleared(self):
        for field in self.model_fields_set:
            value = getattr(self, field)
            if field != "email" and value is None:
                raise ValueError(f"{field} boş olamaz.")
            if value is not None and "\x00" in value:
                raise ValueError(f"{field} geçersiz karakter içeriyor.")
        return self


class UserPasswordChange(BaseModel):
    model_config = ConfigDict(extra="forbid")

    current_password: Password
    new_password: Password
