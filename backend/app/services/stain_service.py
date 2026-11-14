from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models.carpet_stain import CarpetStain


class StainService:
    @staticmethod
    def get_stains_by_order_item(session: Session, order_item_id: int):
        return session.scalars(
            select(CarpetStain)
            .where(CarpetStain.order_item_id == order_item_id)
            .order_by(CarpetStain.created_at)
        ).all()

    @staticmethod
    def get_stain_by_id(session: Session, stain_id: int):
        return session.get(CarpetStain, stain_id)

    @staticmethod
    def create_customer_stain(
        session: Session,
        order_item_id: int,
        customer_id: int,
        stain_data: dict,
    ):
        stain = CarpetStain(
            order_item_id=order_item_id,
            reported_by=customer_id,
            source="customer",
            **stain_data,
        )
        try:
            session.add(stain)
            session.flush()
            session.commit()
            session.refresh(stain)
            return stain
        except Exception:
            session.rollback()
            raise
