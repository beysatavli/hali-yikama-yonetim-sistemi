from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models.vendor_service import VendorServiceModel


class VendorServiceRepository:

    @staticmethod
    def get_by_vendor_id(session: Session, vendor_id: int, include_inactive: bool = False):
        query = select(VendorServiceModel).where(
            VendorServiceModel.vendor_id == vendor_id
        )
        if not include_inactive:
            query = query.where(VendorServiceModel.is_active.is_(True))
        return session.scalars(query.order_by(VendorServiceModel.id)).all()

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
