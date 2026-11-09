from sqlalchemy.orm import Session

from app.models.vendor_service import VendorServiceModel
from app.repositories.vendor_service_repository import VendorServiceRepository


class VendorServicePrice:

    @staticmethod
    def get_services_by_vendor(
        session: Session,
        vendor_id: int
    ):
        return VendorServiceRepository.get_by_vendor_id(
            session,
            vendor_id
        )

    @staticmethod
    def get_service_by_id(
        session: Session,
        service_id: int
    ):
        return VendorServiceRepository.get_by_id(
            session,
            service_id
        )

    @staticmethod
    def create_service(
        session: Session,
        vendor_id: int,
        carpet_type_id: int,
        price_per_sqm: float
    ):
        service = VendorServiceModel(
            vendor_id=vendor_id,
            carpet_type_id=carpet_type_id,
            price_per_sqm=price_per_sqm,
        )

        return VendorServiceRepository.create(
            session,
            service
        )
