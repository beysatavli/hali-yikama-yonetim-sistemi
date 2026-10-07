from sqlalchemy.orm import Session

from app.models.vendor import Vendor
from app.repositories.vendor_repository import VendorRepository


class VendorService:

    @staticmethod
    def get_all_vendors(session: Session):
        return VendorRepository.get_all(session)

    @staticmethod
    def get_vendor_by_id(session: Session, vendor_id: int):
        return VendorRepository.get_by_id(session, vendor_id)

    @staticmethod
    def get_vendor_by_user_id(session: Session, user_id: int):
        return VendorRepository.get_by_user_id(session, user_id)

    @staticmethod
    def create_vendor(
        session: Session,
        user_id: int,
        company_name: str,
        address: str,
        latitude: float,
        longitude: float,
    ):
        vendor = Vendor(
            user_id=user_id,
            company_name=company_name,
            address=address,
            latitude=latitude,
            longitude=longitude,
        )

        return VendorRepository.create(session, vendor)