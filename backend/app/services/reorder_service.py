from collections import defaultdict

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.enums.order_status import OrderStatus
from app.models.carpet import Carpet
from app.models.extra_service import ExtraService
from app.models.order_item import OrderItem
from app.models.order_item_extra_service import OrderItemExtraService
from app.models.quote import Quote
from app.models.quote_decision import QuoteDecision
from app.models.quote_item import QuoteItem
from app.models.user import User
from app.models.vendor import Vendor
from app.models.vendor_extra_service_price import VendorExtraServicePrice
from app.schemas.order_estimate import ReorderDraft, ReorderItem
from app.services.order_policy_service import customer_order
from app.services.vendor_discovery_service import MAX_MONEY, visible_vendor_conditions


def get_reorder_draft(session: Session, customer_id: int, order_id: int) -> ReorderDraft:
    order = customer_order(session, order_id, customer_id)
    if order.status != OrderStatus.DELIVERED:
        raise ValueError("Yalnızca teslim edilmiş siparişler tekrar hazırlanabilir.")
    vendor_id = session.scalar(select(Vendor.id).join(User, User.id == Vendor.owner_user_id).where(
        Vendor.id == order.vendor_id, *visible_vendor_conditions(),
    ))
    if vendor_id is None:
        raise ValueError("Önceki firma yeni siparişe açık değil.")

    carpets = session.execute(
        select(OrderItem.id, Carpet.id, Carpet.name, Carpet.is_active)
        .join(Carpet, Carpet.id == OrderItem.carpet_id)
        .where(OrderItem.order_id == order.id, Carpet.customer_id == customer_id)
        .order_by(OrderItem.id)
    ).all()
    accepted_quote_id = session.scalar(
        select(QuoteDecision.quote_id).join(Quote, Quote.id == QuoteDecision.quote_id)
        .where(QuoteDecision.order_id == order.id, QuoteDecision.decision == "accepted", Quote.quote_type == "final")
        .order_by(QuoteDecision.decided_at.desc(), QuoteDecision.id.desc()).limit(1)
    )
    extras = defaultdict(list)
    if accepted_quote_id is None:
        # Older delivered orders can lack a final quote; reuse their saved requests.
        requested = (
            select(OrderItemExtraService.order_item_id, OrderItemExtraService.extra_service_id)
            .join(OrderItem, OrderItem.id == OrderItemExtraService.order_item_id)
            .where(OrderItem.order_id == order.id)
            .order_by(OrderItemExtraService.extra_service_id)
        )
    else:
        requested = select(QuoteItem.order_item_id, QuoteItem.extra_service_id).where(
            QuoteItem.quote_id == accepted_quote_id, QuoteItem.line_type == "extra_service",
            QuoteItem.order_item_id.is_not(None), QuoteItem.extra_service_id.is_not(None),
        ).order_by(QuoteItem.extra_service_id)
    for item_id, extra_id in session.execute(requested):
        extras[item_id].append(extra_id)
    active_extras = set(session.scalars(
        select(ExtraService.id)
        .join(VendorExtraServicePrice, VendorExtraServicePrice.extra_service_id == ExtraService.id)
        .where(ExtraService.is_active.is_(True), VendorExtraServicePrice.is_active.is_(True),
               VendorExtraServicePrice.vendor_id == vendor_id,
               VendorExtraServicePrice.unit_price.between(0, MAX_MONEY),
               ExtraService.id.in_({extra for ids in extras.values() for extra in ids}))
    ))

    items = [
        ReorderItem(
            carpet_id=carpet_id, name=name,
            extra_service_ids=[extra for extra in extras[item_id] if extra in active_extras],
            unavailable_extra_service_ids=[extra for extra in extras[item_id] if extra not in active_extras],
        )
        for item_id, carpet_id, name, is_active in carpets if is_active
    ]
    return ReorderDraft(
        source_order_id=order.id, vendor_id=vendor_id, items=items,
        archived_carpet_ids=[carpet_id for _, carpet_id, _, is_active in carpets if not is_active],
    )
