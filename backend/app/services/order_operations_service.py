from collections import defaultdict

from sqlalchemy import select
from sqlalchemy.orm import Session, selectinload

from app.auth.vendor_access import has_vendor_role
from app.enums.order_operations import (
    OPERATION_QUEUE_STATUSES, OPERATION_TRANSITIONS, PRODUCTION_ROLES, QUALITY_ROLES, QUALITY_TARGETS,
)
from app.enums.order_status import OrderStatus
from app.models.evidence import CarpetPhoto
from app.models.order import Order
from app.schemas.order import OperationCarpetRead, OperationQueueRead, OrderOperationRead
from app.services.payment_service import PaymentService
from app.services.quality_control_service import can_package, current_quality_results


def list_operation_queue(
    session: Session, user_id: int, vendor_id: int, *, status: OrderStatus | None, offset: int, limit: int,
) -> OperationQueueRead:
    can_produce = has_vendor_role(session, user_id, vendor_id, PRODUCTION_ROLES)
    can_review_quality = has_vendor_role(session, user_id, vendor_id, QUALITY_ROLES)
    if not (can_produce or can_review_quality):
        raise LookupError("Firma operasyonları bulunamadı.")
    if status is not None and status not in OPERATION_QUEUE_STATUSES:
        raise ValueError("Bu sipariş durumu operasyon kuyruğunda bulunmaz.")

    statuses = {status} if status is not None else OPERATION_QUEUE_STATUSES
    rows = session.execute(
        select(Order, PaymentService.accepted_quote_decisions().exists(), PaymentService.verified_payment_exists())
        .where(Order.vendor_id == vendor_id, Order.status.in_(statuses))
        .options(selectinload(Order.items))
        .order_by(Order.updated_at.desc(), Order.id.desc())
        .offset(offset).limit(limit + 1)
    ).all()
    page = rows[:limit]
    item_ids = [carpet.id for order, _, _ in page for carpet in order.items]
    photo_phases: dict[int, set[str]] = defaultdict(set)
    if item_ids:
        photos = session.execute(
            select(CarpetPhoto.order_item_id, CarpetPhoto.phase)
            .where(CarpetPhoto.order_item_id.in_(item_ids), CarpetPhoto.phase.in_({"before", "after"}))
            .distinct()
        )
        for item_id, phase in photos:
            photo_phases[item_id].add(phase)

    quality_results = current_quality_results(
        session, [order.id for order, _, _ in page if order.status == OrderStatus.QUALITY_CONTROL],
    )
    items = []
    for order, quote_accepted, payment_verified in page:
        allowed = [
            target for target in OPERATION_TRANSITIONS.get(order.status, ())
            if payment_verified and (can_review_quality if target in QUALITY_TARGETS else can_produce)
            and (target != OrderStatus.PACKAGED or can_package(order, quality_results))
        ]
        items.append(OrderOperationRead(
            order_id=order.id, order_number=order.order_number, status=order.status, updated_at=order.updated_at,
            quote_accepted=quote_accepted, payment_verified=payment_verified, allowed_next_statuses=allowed,
            carpets=[OperationCarpetRead(
                order_item_id=carpet.id, declared_name=carpet.declared_name, tracking_code=carpet.tracking_code,
                qr_url=f"/api/order-items/{carpet.id}/qr",
                has_before_photo="before" in photo_phases[carpet.id], has_after_photo="after" in photo_phases[carpet.id],
                quality_result=quality_results.get(carpet.id),
            ) for carpet in sorted(order.items, key=lambda item: item.id)],
        ))
    return OperationQueueRead(items=items, offset=offset, limit=limit, has_more=len(rows) > limit)
