from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models.carpet import Carpet


class CarpetRepository:

    @staticmethod
    def get_by_customer_id(session: Session, customer_id: int, *, include_inactive=False):
        query = select(Carpet).where(Carpet.customer_id == customer_id)
        if not include_inactive:
            query = query.where(Carpet.is_active.is_(True))
        return session.scalars(query.order_by(Carpet.id)).all()

    @staticmethod
    def get_by_id(session: Session, carpet_id: int, *, lock=False):
        if not lock:
            return session.get(Carpet, carpet_id)
        return session.scalar(select(Carpet).where(Carpet.id == carpet_id)
                              .execution_options(populate_existing=True).with_for_update())

    @staticmethod
    def create(session: Session, carpet: Carpet):
        session.add(carpet)
        session.commit()
        session.refresh(carpet)
        return carpet

    @staticmethod
    def update(session: Session, carpet: Carpet):
        session.commit()
        session.refresh(carpet)
        return carpet
