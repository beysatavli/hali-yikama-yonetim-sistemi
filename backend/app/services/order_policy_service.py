from sqlalchemy import select
from sqlalchemy.orm import Session

from app.auth.appointment_access import require_active_customer
from app.enums.order_status import OrderStatus
from app.models.order import Order
from app.models.order_policy import OrderMediaConsent, OrderTermsAcceptance


POLICY_VERSION = "demo-2026-11-22"
ESTIMATE_TERMS_VERSION = "estimate-2026-11-29"
TERMS_TEXT = (
    "Demo hizmet koşulları: Firma fiziksel kontrolden sonra kesin ücret ve hizmet "
    "kapsamını bildirir. Müşteri kesin teklifi kabul veya reddedebilir. Kabul "
    "edilen siparişte yıkama doğrulanmış ödemeden sonra başlar."
)
STAIN_TERMS_TEXT = (
    "Lekenin türü, yaşı, halı malzemesi ve önceki müdahaleler nedeniyle "
    "lekenin tamamen çıkması garanti edilemez."
)
PHOTO_STORAGE_TEXT = (
    "Bu siparişte halı fotoğraflarının işlem ve kontrol kanıtı olarak saklanmasına "
    "izin veriyorum. İznimi geri çektiğimde bu siparişe yeni fotoğraf eklenmez."
)
AI_ANALYSIS_TEXT = (
    "Bu siparişteki halı fotoğrafının leke ve hasar tahmini için analiz edilmesine "
    "ve bu amaçla yapılandırılan analiz hizmetine iletilmesine izin veriyorum. "
    "İznimi geri çektiğimde bu sipariş için yeni analiz başlatılmaz."
)
MEDIA_CONSENT_TEXTS = {"photo_storage": PHOTO_STORAGE_TEXT, "ai_analysis": AI_ANALYSIS_TEXT}


def customer_order(session: Session, order_id: int, customer_id: int, *, lock: bool = False) -> Order:
    statement = select(Order).where(Order.id == order_id, Order.customer_id == customer_id)
    if lock:
        statement = statement.with_for_update(of=Order)
    order = session.scalar(statement)
    if order is None:
        raise LookupError("Sipariş bulunamadı.")
    require_active_customer(session, customer_id)
    return order


def has_accepted_terms(session: Session, order: Order) -> bool:
    return accepted_terms(session, order) is not None


def accepted_terms(session: Session, order: Order) -> OrderTermsAcceptance | None:
    return session.scalar(select(OrderTermsAcceptance).where(
        OrderTermsAcceptance.order_id == order.id,
        OrderTermsAcceptance.customer_id == order.customer_id,
    ).order_by(OrderTermsAcceptance.id.desc()).limit(1))


def estimate_terms(return_fee: str) -> dict[str, str]:
    if return_fee == "0.00":
        return_condition = "Kesin teklif reddedilirse geri teslim bedeli alınmaz."
    else:
        return_condition = f"Kesin teklif reddedilirse geri teslim hizmet bedeli {return_fee} TRY olabilir."
    return {"version": ESTIMATE_TERMS_VERSION, "text": f"{TERMS_TEXT} {STAIN_TERMS_TEXT} {return_condition}"}


def accept_terms(session: Session, order: Order, version: str) -> None:
    if order.status in {OrderStatus.CANCELLED.value, OrderStatus.RETURNED.value}:
        raise ValueError("Bu sipariş için hizmet koşulları kaydedilemez.")
    recorded = accepted_terms(session, order)
    if version != POLICY_VERSION and (recorded is None or version != recorded.terms_version):
        raise ValueError("Hizmet koşulları güncellendi; güncel metni inceleyin.")
    if recorded is None:
        record_terms(session, order, version, TERMS_TEXT)


def record_terms(session: Session, order: Order, version: str, text: str) -> None:
    session.add(OrderTermsAcceptance(order_id=order.id, customer_id=order.customer_id,
                                     terms_version=version, terms_text=text))
    session.flush()


def photo_storage_consent(session: Session, order: Order) -> str | None:
    return media_consent(session, order, "photo_storage")


def media_consent(session: Session, order: Order, consent_type: str) -> str | None:
    return session.scalar(select(OrderMediaConsent.decision).where(
        OrderMediaConsent.order_id == order.id,
        OrderMediaConsent.customer_id == order.customer_id,
        OrderMediaConsent.consent_type == consent_type,
    ).order_by(OrderMediaConsent.recorded_at.desc(), OrderMediaConsent.id.desc()).limit(1))


def record_media_consent(session: Session, order: Order, consent_type: str, version: str, decision: str) -> None:
    if version != POLICY_VERSION:
        raise ValueError("Medya izni metni güncellendi; güncel metni inceleyin.")
    if media_consent(session, order, consent_type) != decision:
        session.add(OrderMediaConsent(order_id=order.id, customer_id=order.customer_id, consent_type=consent_type,
                                      decision=decision, consent_version=version,
                                      consent_text=MEDIA_CONSENT_TEXTS[consent_type]))
        session.flush()
