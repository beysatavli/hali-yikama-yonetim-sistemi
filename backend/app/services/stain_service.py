from sqlalchemy import select
from sqlalchemy.orm import Session

from app.auth.evidence_access import evidence_context, require_customer_report
from app.models.carpet_stain import CarpetStain
from app.models.stain_type import StainType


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
        _, order, actor = evidence_context(session, customer_id, order_item_id, lock=True)
        require_customer_report(order, actor)
        stain_type = session.get(StainType, stain_data["stain_type_id"])
        if stain_type is None or not stain_type.is_active:
            raise ValueError("Aktif leke türü bulunamadı.")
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
