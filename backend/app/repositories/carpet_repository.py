from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models.carpet import Carpet


class CarpetRepository:

    @staticmethod
    def get_by_customer_id(session: Session, customer_id: int):
        return session.scalars(
            select(Carpet).where(Carpet.customer_id == customer_id)
        ).all()

    @staticmethod
    def get_by_id(session: Session, carpet_id: int):
        return session.get(Carpet, carpet_id)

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