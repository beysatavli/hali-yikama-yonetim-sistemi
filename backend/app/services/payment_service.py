from contextlib import nullcontext
from datetime import datetime, timezone
from uuid import UUID

from pydantic import TypeAdapter
from sqlalchemy import select
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.orm import Session

from app.enums.order_status import OrderStatus
from app.models.campaign import CampaignRedemption
from app.models.order import Order
from app.models.payment import Payment, PaymentEvent
from app.models.quote import Quote
from app.models.quote_decision import QuoteDecision
from app.services.order_policy_service import has_accepted_terms
from app.schemas.payment import PaymentProvider, ProviderPaymentBinding, VerifiedPaymentResult


ACTIVE_STATUSES = ("pending", "processing")
PROVIDER_NAME = TypeAdapter(PaymentProvider)


class PaymentService:
    @staticmethod
    def accepted_quote_decisions():
        return (
            select(QuoteDecision.id)
            .join(Quote, (Quote.id == QuoteDecision.quote_id) & (Quote.order_id == QuoteDecision.order_id))
            .where(
                QuoteDecision.order_id == Order.id,
                QuoteDecision.customer_id == Order.customer_id,
                QuoteDecision.decision == "accepted",
                Quote.quote_type == "final",
                Quote.status == "sent",
            )
            .correlate(Order)
        )

    @staticmethod
    def _verified_payment_conditions():
        verified_event = select(PaymentEvent.id).where(
            PaymentEvent.payment_id == Payment.id,
            PaymentEvent.provider == Payment.provider,
            PaymentEvent.event_type == "succeeded",
            PaymentEvent.status == "processed",
            PaymentEvent.signature_verified.is_(True),
        ).correlate(Payment).exists()
        return (
            Payment.status == "succeeded",
            Payment.paid_at.is_not(None),
            Payment.verified_at.is_not(None),
            Payment.amount > 0,
            Payment.amount == QuoteDecision.total_amount,
            Payment.currency == QuoteDecision.currency,
            verified_event,
        )

    @staticmethod
    def verified_payment_exists():
        return (
            PaymentService.accepted_quote_decisions()
            .join(Payment, (Payment.quote_decision_id == QuoteDecision.id) & (Payment.order_id == QuoteDecision.order_id))
            .where(*PaymentService._verified_payment_conditions())
            .exists()
        )

    @staticmethod
    def payment_attempt_is_verified():
        return (
            PaymentService.accepted_quote_decisions()
            .where(QuoteDecision.id == Payment.quote_decision_id, Payment.order_id == Order.id,
                   *PaymentService._verified_payment_conditions())
            .correlate(Order, Payment)
            .exists()
        )

    @staticmethod
    def get_customer_payment(session: Session, customer_id: int, order_id: int) -> Payment | None:
        return session.scalar(
            select(Payment).join(Order, Order.id == Payment.order_id)
            .where(Payment.order_id == order_id, Order.customer_id == customer_id)
            .order_by((Payment.status == "succeeded").desc(), Payment.id.desc())
            .limit(1)
        )

    @staticmethod
    def begin(
        session: Session, customer_id: int, order_id: int, provider: str, *,
        idempotency_key: UUID | None = None, manage_transaction: bool = True,
    ) -> Payment:
        """Reserve a local attempt with the server's configured provider."""
        provider = PROVIDER_NAME.validate_python(provider, strict=True)
        with session.begin() if manage_transaction else nullcontext():
            order = session.scalar(
                select(Order).where(Order.id == order_id, Order.customer_id == customer_id)
                .with_for_update()
            )
            if order is None:
                raise LookupError("Sipariş bulunamadı.")
            if idempotency_key is not None:
                previous = session.scalar(select(Payment).where(Payment.idempotency_key == idempotency_key))
                if previous is not None:
                    if previous.order_id == order.id and previous.provider == provider:
                        return previous
                    raise ValueError("Ödeme istek anahtarı daha önce kullanılmış.")
            if order.status != OrderStatus.AWAITING_PAYMENT.value:
                raise ValueError("Sipariş ödeme beklemiyor.")

            decision = session.scalar(
                select(QuoteDecision).where(
                    QuoteDecision.order_id == order_id,
                    QuoteDecision.customer_id == customer_id,
                    QuoteDecision.decision == "accepted",
                )
            )
            if decision is None or decision.total_amount <= 0:
                raise ValueError("Ödeme için pozitif tutarlı kabul edilmiş kesin teklif gereklidir.")
            if not has_accepted_terms(session, order):
                raise ValueError("Ödemeden önce hizmet koşullarını kabul edin.")
            existing = session.scalars(
                select(Payment).where(
                    Payment.order_id == order_id,
                    Payment.status.in_((*ACTIVE_STATUSES, "succeeded")),
                ).limit(2)
            ).all()
            if existing:
                if len(existing) != 1 or existing[0].status == "succeeded" or existing[0].provider != provider:
                    raise ValueError("Mevcut ödeme mutabakatı tamamlanmalıdır.")
                if idempotency_key is not None and existing[0].idempotency_key != idempotency_key:
                    raise ValueError("Mevcut ödeme denemesinin istek anahtarını kullanın.")
                return existing[0]

            payment = Payment(
                order_id=order_id, quote_decision_id=decision.id, provider=provider,
                amount=decision.total_amount, currency=decision.currency,
            )
            if idempotency_key is not None:
                payment.idempotency_key = idempotency_key
            session.add(payment)
            session.flush()
            return payment

    @staticmethod
    def bind_provider_payment(
        session: Session, binding: ProviderPaymentBinding, *, manage_transaction: bool = True,
    ) -> Payment:
        """Persist the provider reference returned for this attempt."""
        with session.begin() if manage_transaction else nullcontext():
            order, payment = PaymentService._lock_attempt(session, binding)
            if payment.provider_payment_id == binding.provider_payment_id and payment.status != "pending":
                return payment
            if (
                payment.provider_payment_id not in {None, binding.provider_payment_id}
                or payment.status != "pending"
                or order.status != OrderStatus.AWAITING_PAYMENT.value
            ):
                raise ValueError("Sağlayıcı ödeme kimliği bu denemeyle eşleşmiyor.")
            payment.provider_payment_id = binding.provider_payment_id
            payment.status = "processing"
            return payment

    @staticmethod
    def apply_verified_result(
        session: Session, result: VerifiedPaymentResult, *, manage_transaction: bool = True,
    ) -> Payment:
        """Apply the adapter's verified final result in a single transaction."""
        with session.begin() if manage_transaction else nullcontext():
            order, payment = PaymentService._lock_attempt(session, result)
            if (
                payment.provider_payment_id != result.provider_payment_id
                or payment.amount != result.amount or payment.currency != result.currency
            ):
                raise ValueError("Sağlayıcı sonucu ödeme kimliği, tutarı veya para birimiyle eşleşmiyor.")

            event = PaymentService._record_event(session, payment, result)
            if event.status == "processed":
                return payment
            if event.status == "rejected":
                raise ValueError("Reddedilmiş bir bildirim yeniden işlenemez.")
            if payment.status == "processing" and order.status == OrderStatus.AWAITING_PAYMENT.value:
                payment.status = result.status
                if result.status == "succeeded":
                    payment.paid_at = result.paid_at
                    payment.verified_at = datetime.now(timezone.utc)
                    session.flush()
                    redemption = session.scalar(
                        select(CampaignRedemption)
                        .join(QuoteDecision, QuoteDecision.campaign_redemption_id == CampaignRedemption.id)
                        .where(QuoteDecision.id == payment.quote_decision_id)
                        .with_for_update(of=CampaignRedemption)
                    )
                    if redemption is not None:
                        if redemption.status != "reserved":
                            raise ValueError("Kampanya kullanımı ödeme için ayrılmış olmalıdır.")
                        redemption.status = "applied"
                    order.status = OrderStatus.PAID.value
                elif result.status == "failed":
                    payment.failure_reason = "Sağlayıcı ödemeyi başarısız olarak doğruladı."
            elif payment.status != result.status or payment.paid_at != result.paid_at:
                raise ValueError("Sağlayıcı sonucu mevcut ödeme durumuyla çelişiyor.")

            event.signature_verified = True
            event.status = "processed"
            event.processing_error = None
            return payment

    @staticmethod
    def _lock_attempt(session: Session, binding: ProviderPaymentBinding) -> tuple[Order, Payment]:
        match = (
            Payment.provider == binding.provider,
            Payment.idempotency_key == binding.attempt_key,
        )
        order_id = session.scalar(select(Payment.order_id).where(*match))
        if order_id is None:
            raise LookupError("Ödeme bulunamadı.")
        order = session.scalar(select(Order).where(Order.id == order_id).with_for_update())
        payment = session.scalar(select(Payment).where(*match).with_for_update())
        return order, payment

    @staticmethod
    def _record_event(session: Session, payment: Payment, result: VerifiedPaymentResult) -> PaymentEvent:
        # Kart bilgisi, imza veya sağlayıcının ham gövdesi bu kayda taşınmaz.
        payload = {"amount": str(payment.amount), "currency": payment.currency}
        if result.paid_at is not None:
            payload["paid_at"] = result.paid_at.astimezone(timezone.utc).isoformat()
        event = session.scalar(
            insert(PaymentEvent).values(
                payment_id=payment.id, provider=result.provider,
                provider_event_id=result.provider_event_id, event_type=result.status,
                payload=payload,
            ).on_conflict_do_nothing(index_elements=["provider", "provider_event_id"])
            .returning(PaymentEvent)
        )
        if event is None:
            event = session.scalar(
                select(PaymentEvent).where(
                    PaymentEvent.provider == result.provider,
                    PaymentEvent.provider_event_id == result.provider_event_id,
                )
            )
            if (event.payment_id, event.event_type, event.payload) != (payment.id, result.status, payload):
                raise ValueError("Bildirim kimliği farklı bir sonuç için daha önce kullanılmış.")
        return event
