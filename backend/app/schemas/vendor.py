from pydantic import BaseModel


class VendorCreate(BaseModel):
    user_id: int
    company_name: str
    address: str
    latitude: float
    longitude: float