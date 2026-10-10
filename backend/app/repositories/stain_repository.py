from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models.stain import Stain


class StainRepository:

    @staticmethod
    def get_by_carpet_id(session: Session, carpet_id: int):
        return session.scalars(
            select(Stain).where(Stain.carpet_id == carpet_id)
        ).all()

    @staticmethod
    def get_by_id(session: Session, stain_id: int):
        return session.get(Stain, stain_id)

    @staticmethod
    def create(session: Session, stain: Stain):
        session.add(stain)
        session.commit()
        session.refresh(stain)
        return stain
    