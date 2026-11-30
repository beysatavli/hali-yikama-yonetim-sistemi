from datetime import datetime, timezone
from uuid import UUID

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.models.order import Order
from app.models.payment import Payment, Refund
from app.models.user import User
from app.models.vendor import Vendor
from app.repositories.search import matches_order
from app.schemas.admin_refund import AdminRefundDetail, AdminRefundPage, AdminRefundRead, AdminRefundRequest, AdminRefundStatus
from app.services.admin_audit_service import record_admin_action
from app.services.demo_payment_service import DEMO_PAYMENT_PROVIDER
from app.services.payment_service import PaymentService


def _refunds_query():
    return (
        select(
            Refund.id, Refund.payment_id, Payment.order_id, Order.order_number,
            User.full_name.label("customer_name"), Vendor.company_name.label("vendor_name"), Refund.status,
            Refund.amount, Refund.currency, Refund.created_at, Refund.refunded_at,
        )
        .select_from(Refund)
        .join(Payment, Payment.id == Refund.payment_id)
        .join(Order, Order.id == Payment.order_id)
        .join(User, User.id == Order.customer_id)
        .join(Vendor, Vendor.id == Order.vendor_id)
    )


def list_refunds(
    session: Session, *, q: str | None, status: AdminRefundStatus | None, offset: int, limit: int,
    vendor_id: int | None = None,
) -> AdminRefundPage:
    statement = _refunds_query()
    if vendor_id is not None:
        statement = statement.where(Order.vendor_id == vendor_id)
    if q:
        statement = statement.where(matches_order(q))
    if status:
        statement = statement.where(Refund.status == status)
    rows = session.execute(
        statement.order_by(Refund.created_at.desc(), Refund.id.desc()).offset(offset).limit(limit + 1)
    ).mappings().all()
    return AdminRefundPage(
        items=[AdminRefundRead.model_validate(row) for row in rows[:limit]],
        offset=offset, limit=limit, has_more=len(rows) > limit,
    )


def get_admin_refund(session: Session, refund_id: int) -> AdminRefundDetail | None:
    statement = _refunds_query().add_columns(
        Refund.reason, Refund.provider, Payment.amount.label("payment_amount"), Refund.updated_at,
    ).where(Refund.id == refund_id)
    row = session.execute(statement).mappings().one_or_none()
    return AdminRefundDetail.model_validate(row) if row is not None else None


def request_refund(
    session: Session, admin_id: int, body: AdminRefundRequest, *, request_id: UUID,
) -> tuple[Refund, bool]:
    payment = session.scalar(
        select(Payment).join(Order, Order.id == Payment.order_id)
        .where(Payment.id == body.payment_id, PaymentService.payment_attempt_is_verified())
        .with_for_update(of=Payment)
    )
    if payment is None:
        raise LookupError("Doğrulanmış ödeme bulunamadı.")
    previous = session.scalar(select(Refund).where(Refund.idempotency_key == body.idempotency_key))
    if previous is not None:
        if (previous.payment_id, previous.amount, previous.reason) != (payment.id, body.amount, body.reason):
            raise ValueError("İade istek anahtarı farklı bir işlemde kullanılmış.")
        return previous, False
    reserved = session.scalar(select(func.coalesce(func.sum(Refund.amount), 0)).where(
        Refund.payment_id == payment.id, Refund.status.in_(("pending", "processing", "succeeded")),
    ))
    if body.amount + reserved > payment.amount:
        raise ValueError("İade tutarı kullanılabilir ödeme bakiyesini aşıyor.")
    refund = Refund(
        payment_id=payment.id, requested_by=admin_id, amount=body.amount, currency=payment.currency,
        provider=payment.provider, reason=body.reason, idempotency_key=body.idempotency_key,
    )
    session.add(refund)
    session.flush()
    record_admin_action(
        session, actor_id=admin_id, action_type="refund_requested", resource_type="refund", resource_id=refund.id,
        summary="Ödeme için iade talebi açıldı.",
        details={"payment_id": payment.id, "amount": str(refund.amount), "currency": refund.currency},
        request_id=request_id,
    )
    return refund, True


def settle_demo_refund(
    session: Session, admin_id: int, refund_id: int, outcome: str, *, request_id: UUID,
) -> Refund:
    payment = session.scalar(
        select(Payment).join(Refund, Refund.payment_id == Payment.id).join(Order, Order.id == Payment.order_id)
        .where(Refund.id == refund_id, Refund.provider == DEMO_PAYMENT_PROVIDER,
               Payment.provider == DEMO_PAYMENT_PROVIDER, PaymentService.payment_attempt_is_verified())
        .with_for_update(of=Payment)
    )
    if payment is None:
        raise LookupError("Demo iade kaydı bulunamadı.")
    refund = session.scalar(select(Refund).where(Refund.id == refund_id).with_for_update())
    if refund.status == outcome:
        return refund
    if refund.status not in {"pending", "processing"}:
        raise ValueError("Sonuçlanmış bir iade değiştirilemez.")
    refund.status = "processing"
    session.flush()
    refund.status = outcome
    if outcome == "succeeded":
        refunded_at = datetime.now(timezone.utc)
        refund.provider_refund_id = f"demo_refund_{refund.id}"
        refund.refunded_at = refunded_at
        refund.verified_at = refunded_at
    else:
        refund.failure_reason = "Demo sağlayıcı iadeyi başarısız olarak sonuçlandırdı."
    session.flush()
    record_admin_action(
        session, actor_id=admin_id, action_type="demo_refund_resolved", resource_type="refund", resource_id=refund.id,
        summary="Demo iade sonucu kaydedildi.",
        details={"payment_id": payment.id, "status": refund.status}, request_id=request_id,
    )
    return refund


def cancel_pending_refund(session: Session, admin_id: int, refund_id: int, *, request_id: UUID) -> Refund:
    # The refund guard and all refund writers acquire the parent payment lock first.
    payment_id = session.scalar(select(Payment.id).join(Refund, Refund.payment_id == Payment.id).where(
        Refund.id == refund_id,
    ).with_for_update(of=Payment))
    if payment_id is None:
        raise LookupError("İade kaydı bulunamadı.")
    refund = session.scalar(select(Refund).where(Refund.id == refund_id).with_for_update())
    if refund.status == "cancelled":
        return refund
    if refund.status != "pending":
        raise ValueError("Yalnızca bekleyen iade isteği iptal edilebilir.")
    refund.status = "cancelled"
    session.flush()
    record_admin_action(
        session, actor_id=admin_id, action_type="refund_cancelled", resource_type="refund", resource_id=refund.id,
        summary="Bekleyen iade talebi iptal edildi.", details={"payment_id": payment_id}, request_id=request_id,
    )
    return refund
