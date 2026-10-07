from pydantic import BaseModel


class UserCreate(BaseModel):
    full_name: str
    phone_number: str
    email: str | None = None
    password: str
    role: str = "customer"

class UserLogin(BaseModel):
    phone_number: str
    password: str