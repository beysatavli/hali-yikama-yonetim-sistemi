from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models.vendor import Vendor


class VendorRepository:

    @staticmethod
    def get_all(session: Session):
        return session.scalars(select(Vendor)).all()

    @staticmethod
    def get_by_id(session: Session, vendor_id: int):
        return session.get(Vendor, vendor_id)

    @staticmethod
    def get_by_user_id(session: Session, user_id: int):
        return session.scalars(
            select(Vendor).where(
                Vendor.owner_user_id == user_id,
                Vendor.deleted_at.is_(None),
            ).limit(1)
        ).first()

    @staticmethod
    def create(session: Session, vendor: Vendor):
        session.add(vendor)
        session.flush()
        session.commit()
        session.refresh(vendor)

        return vendor

    @staticmethod
    def update(session: Session, vendor: Vendor):
        session.flush()
        session.commit()
        session.refresh(vendor)
        return vendor
