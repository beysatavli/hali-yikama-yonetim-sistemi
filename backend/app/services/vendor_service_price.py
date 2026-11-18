from sqlalchemy.orm import Session

from app.models.vendor_service import VendorServiceModel
from app.repositories.vendor_service_repository import VendorServiceRepository


class VendorServicePrice:

    @staticmethod
    def get_services_by_vendor(
        session: Session,
        vendor_id: int,
        include_inactive: bool = False,
    ):
        return VendorServiceRepository.get_by_vendor_id(
            session,
            vendor_id,
            include_inactive=include_inactive,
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
    @staticmethod
    def update_service(
        session: Session,
        service_id: int,
        vendor_id: int,
        price_per_sqm: float
    ):
        service = VendorServiceRepository.get_by_id(
            session, service_id
        )

        if service is None or service.vendor_id != vendor_id:
            return None

        service.price_per_sqm = price_per_sqm
        session.commit()
        session.refresh(service)

        return service

    @staticmethod
    def update_status(session: Session, service_id: int, vendor_id: int, is_active: bool):
        service = VendorServiceRepository.get_by_id(session, service_id)
        if service is None or service.vendor_id != vendor_id:
            return None
        service.is_active = is_active
        session.commit()
        session.refresh(service)
        return service
