
from sqlalchemy import select
from sqlalchemy.orm import Session, selectinload

from app.models.order import Order
from app.models.order_item import OrderItem


class OrderRepository:

    @staticmethod
    def create(session: Session, order: Order) -> Order:
        session.add(order)
        session.flush()
        return order

    @staticmethod
    def get_by_id(session: Session, order_id: int) -> Order | None:
        statement = (
            select(Order)
            .options(selectinload(Order.items).selectinload(OrderItem.extra_service_requests), selectinload(Order.addresses))
            .where(Order.id == order_id)
        )
        return session.scalar(statement)

    @staticmethod
    def get_by_customer_id(session: Session, customer_id: int):
        return (
            session.scalars(
                select(Order)
                .options(selectinload(Order.items).selectinload(OrderItem.extra_service_requests), selectinload(Order.addresses))
                .where(Order.customer_id == customer_id)
                .order_by(Order.created_at.desc())
            ).all()
        )

    @staticmethod
    def get_by_vendor_id(session: Session, vendor_id: int):
        return (
            session.scalars(
                select(Order)
                .options(selectinload(Order.items).selectinload(OrderItem.extra_service_requests), selectinload(Order.addresses))
                .where(Order.vendor_id == vendor_id)
                .order_by(Order.created_at.desc())
            ).all()
        )

    
    @staticmethod
    def update(session: Session, order: Order) -> Order:
        session.flush()
        return order

