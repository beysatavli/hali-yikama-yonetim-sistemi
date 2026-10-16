from pydantic import BaseModel, ConfigDict, Field, StringConstraints
from typing import Annotated


PhoneNumber = Annotated[
    str,
    StringConstraints(
        strip_whitespace=True,
        min_length=1,
        max_length=15,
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
    email: str | None = Field(default=None, max_length=100)
    password: Password


class UserLogin(BaseModel):
    phone_number: PhoneNumber
    password: Password
