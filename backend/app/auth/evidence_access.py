from sqlalchemy import select
from sqlalchemy.orm import Session

from app.auth.appointment_access import require_active_user
from app.auth.vendor_access import has_vendor_role
from app.models.carpet_inspection import CarpetInspection
from app.models.order import Order
from app.models.order_item import OrderItem
from app.models.quote import Quote
from app.models.quote_item import QuoteItem


EVIDENCE_ROLES = {"vendor_owner", "vendor_manager", "operations_staff", "quality_control"}
CUSTOMER_REPORT_STATUSES = {"pending", "pickup_scheduled"}


def evidence_context(session: Session, user_id: int, item_id: int, *, lock=False):
    statement = select(OrderItem).where(OrderItem.id == item_id)
    if lock:
        statement = statement.with_for_update()
    item = session.scalar(statement)
    if item is None:
        raise LookupError("Sipariş halısı bulunamadı.")
    statement = select(Order).where(Order.id == item.order_id)
    if lock:
        statement = statement.with_for_update()
    order = session.scalar(statement)
    user = require_active_user(session, user_id)
    if order is None:
        raise LookupError("Sipariş bulunamadı.")
    if order.customer_id == user.id and any(role.code == "customer" for role in user.roles):
        return item, order, "customer"
    if has_vendor_role(session, user_id, order.vendor_id, EVIDENCE_ROLES):
        return item, order, "facility"
    raise LookupError("Sipariş halısı bulunamadı.")


def require_customer_report(order: Order, actor: str):
    if actor != "customer":
        raise PermissionError("Müşteri beyanını siparişin müşterisi kaydetmelidir.")
    if order.status not in CUSTOMER_REPORT_STATUSES:
        raise ValueError("Müşteri beyanı yalnızca alımdan önce kaydedilebilir.")


def require_inspection_evidence(session: Session, order: Order, item_id: int, inspection_id: int):
    if order.status != "under_inspection":
        raise ValueError("Kontrol kanıtı fiziksel kontrol aşamasında kaydedilebilir.")
    latest = session.scalar(
        select(CarpetInspection)
        .where(CarpetInspection.order_item_id == item_id)
        .order_by(CarpetInspection.version_number.desc())
        .limit(1)
    )
    if latest is None or latest.id != inspection_id:
        raise ValueError("Kanıtı halının son fiziksel kontrol sürümüne bağlayın.")
    frozen = session.scalar(
        select(QuoteItem.id)
        .join(Quote, Quote.id == QuoteItem.quote_id)
        .where(QuoteItem.inspection_id == inspection_id, Quote.sent_at.is_not(None))
        .limit(1)
    )
    if frozen is not None:
        raise ValueError("Gönderilmiş teklifin kontrol kanıtı korunur; yeni kontrol sürümü oluşturun.")
    return latest


def observation_context(session: Session, user_id: int, item_id: int, inspection_id: int | None):
    item, order, actor = evidence_context(session, user_id, item_id, lock=True)
    if inspection_id is None:
        require_customer_report(order, actor)
        return "customer"
    if actor != "facility":
        raise PermissionError("Tesis gözlemini yetkili firma personeli kaydetmelidir.")
    inspection = require_inspection_evidence(session, order, item.id, inspection_id)
    if inspection.inspected_by != user_id:
        raise PermissionError("Leke ve hasarı fiziksel kontrolü yapan kişi kaydetmelidir.")
    return "facility"
