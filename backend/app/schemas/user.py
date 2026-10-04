from pydantic import BaseModel


class UserCreate(BaseModel):
    full_name: str
    phone_number: str
    email: str | None = None
    password: str
    role: str = "customer"