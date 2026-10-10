from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models.extra_service import ExtraService


class ExtraServiceRepository:

    @staticmethod
    def get_by_vendor_id(
        session: Session,
        vendor_id: int
    ):
        return session.scalars(
            select(ExtraService).where(
                ExtraService.vendor_id == vendor_id
            )
        ).all()

    @staticmethod
    def get_by_id(
        session: Session,
        service_id: int
    ):
        return session.get(ExtraService, service_id)

    @staticmethod
    def create(
        session: Session,
        service: ExtraService
    ):
        session.add(service)
        session.commit()
        session.refresh(service)
        return service

    
    @staticmethod
    def update(session: Session, service: ExtraService):
        session.commit()
        session.refresh(service)
        return service
