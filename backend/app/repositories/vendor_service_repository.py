from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models.vendor_service import VendorServiceModel


class VendorServiceRepository:

    @staticmethod
    def get_by_vendor_id(session: Session, vendor_id: int):
        return session.scalars(
            select(VendorServiceModel).where(
                VendorServiceModel.vendor_id == vendor_id,
                VendorServiceModel.is_active.is_(True),
            )
        ).all()

    @staticmethod
    def get_by_id(session: Session, service_id: int):
        return session.get(VendorServiceModel, service_id)

    @staticmethod
    def create(
        session: Session,
        service: VendorServiceModel
    ):
        session.add(service)
        session.flush()
        session.commit()
        session.refresh(service)

        return service
