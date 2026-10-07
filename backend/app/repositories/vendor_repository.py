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
        return session.scalar(
            select(Vendor).where(Vendor.user_id == user_id)
        )

    @staticmethod
    def create(session: Session, vendor: Vendor):
        session.add(vendor)
        session.commit()
        session.refresh(vendor)

        return vendor