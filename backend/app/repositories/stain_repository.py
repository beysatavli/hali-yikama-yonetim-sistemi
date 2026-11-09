from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models.carpet_stain import CarpetStain


class StainRepository:
    @staticmethod
    def get_by_order_item_id(session: Session, order_item_id: int):
        return session.scalars(
            select(CarpetStain)
            .where(CarpetStain.order_item_id == order_item_id)
            .order_by(CarpetStain.created_at)
        ).all()

    @staticmethod
    def get_by_id(session: Session, stain_id: int):
        return session.get(CarpetStain, stain_id)
