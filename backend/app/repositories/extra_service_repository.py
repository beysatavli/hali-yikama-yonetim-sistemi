from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models.extra_service import ExtraService
from app.models.vendor_extra_service_price import VendorExtraServicePrice


class ExtraServiceRepository:
    @staticmethod
    def get_catalog(session: Session):
        return session.scalars(
            select(ExtraService)
            .where(ExtraService.is_active.is_(True))
            .order_by(ExtraService.name)
        ).all()

    @staticmethod
    def get_by_vendor_id(session: Session, vendor_id: int):
        return session.execute(
            select(VendorExtraServicePrice, ExtraService)
            .join(ExtraService, ExtraService.id == VendorExtraServicePrice.extra_service_id)
            .where(
                VendorExtraServicePrice.vendor_id == vendor_id,
                VendorExtraServicePrice.is_active.is_(True),
                ExtraService.is_active.is_(True),
            )
            .order_by(ExtraService.name)
        ).all()

    @staticmethod
    def get_price_by_id(session: Session, price_id: int):
        return session.get(VendorExtraServicePrice, price_id)

    @staticmethod
    def get_catalog_item(session: Session, service_id: int):
        return session.get(ExtraService, service_id)

    @staticmethod
    def create_price(session: Session, price: VendorExtraServicePrice):
        try:
            session.add(price)
            session.flush()
            session.commit()
            session.refresh(price)
            return price
        except Exception:
            session.rollback()
            raise

    @staticmethod
    def save_price(session: Session, price: VendorExtraServicePrice):
        try:
            session.flush()
            session.commit()
            session.refresh(price)
            return price
        except Exception:
            session.rollback()
            raise
