
from sqlalchemy.orm import Session

from app.models.order import Order


class OrderRepository:

    @staticmethod
    def create(session: Session, order: Order) -> Order:
        session.add(order)
        session.commit()
        session.refresh(order)
        return order

    @staticmethod
    def get_by_id(session: Session, order_id: int) -> Order | None:
        return session.get(Order, order_id)

    @staticmethod
    def get_by_customer_id(session: Session, customer_id: int):
        return (
            session.query(Order)
            .filter(Order.customer_id == customer_id)
            .order_by(Order.created_at.desc())
            .all()
        )

    @staticmethod
    def get_by_vendor_id(session: Session, vendor_id: int):
        return (
            session.query(Order)
            .filter(Order.vendor_id == vendor_id)
            .order_by(Order.created_at.desc())
            .all()
        )

    
    @staticmethod
    def update(session: Session, order: Order) -> Order:
        session.commit()
        session.refresh(order)
        return order

