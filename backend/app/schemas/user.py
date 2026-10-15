from pydantic import BaseModel, ConfigDict


class UserCreate(BaseModel):
    model_config = ConfigDict(extra="forbid")

    full_name: str
    phone_number: str
    email: str | None = None
    password: str


class UserLogin(BaseModel):
    phone_number: str
    password: str
