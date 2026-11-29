from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.models.order import Order
from app.models.quote import Quote
from app.models.quote_decision import QuoteDecision
from app.models.quote_item import QuoteItem


class QuoteRepository:
    @staticmethod
    def get_order(session: Session, order_id: int, lock: bool = False):
        statement = select(Order).where(Order.id == order_id)
        if lock:
            statement = statement.with_for_update()
        return session.scalar(statement)

    @staticmethod
    def get_quote(session: Session, quote_id: int, lock: bool = False):
        statement = select(Quote).where(Quote.id == quote_id)
        if lock:
            statement = statement.with_for_update()
        return session.scalar(statement)

    @staticmethod
    def get_latest_version(session: Session, order_id: int) -> int:
        return session.scalar(
            select(func.max(Quote.version_number)).where(Quote.order_id == order_id)
        ) or 0

    @staticmethod
    def get_items(session: Session, quote_id: int):
        return session.scalars(
            select(QuoteItem).where(QuoteItem.quote_id == quote_id).order_by(QuoteItem.id)
        ).all()

    @staticmethod
    def get_decision(session: Session, quote_id: int):
        return session.scalar(select(QuoteDecision).where(QuoteDecision.quote_id == quote_id))

    @staticmethod
    def get_order_quotes(session: Session, order_id: int):
        return session.scalars(
            select(Quote).where(Quote.order_id == order_id).order_by(Quote.version_number.desc())
        ).all()
