from datetime import datetime, timezone

from sqlalchemy.orm import Session

from app.models.payment import Payment
from app.schemas.payment import DemoPaymentRequest, ProviderPaymentBinding, VerifiedPaymentResult
from app.services.payment_service import ACTIVE_STATUSES, PaymentService


DEMO_PAYMENT_PROVIDER = "demo_rehearsal"


def settle_demo_payment(session: Session, customer_id: int, order_id: int, body: DemoPaymentRequest) -> Payment:
    payment = PaymentService.begin(
        session, customer_id, order_id, DEMO_PAYMENT_PROVIDER,
        idempotency_key=body.idempotency_key, manage_transaction=False,
    )
    if payment.status not in ACTIVE_STATUSES:
        if payment.status != body.outcome:
            raise ValueError("Bu istek anahtarı farklı bir ödeme sonucuna ait.")
        return payment
    binding = ProviderPaymentBinding(
        provider=DEMO_PAYMENT_PROVIDER, attempt_key=payment.idempotency_key,
        provider_payment_id=payment.provider_payment_id or f"demo_receipt_{payment.id}",
    )
    PaymentService.bind_provider_payment(session, binding, manage_transaction=False)
    session.flush()
    return PaymentService.apply_verified_result(
        session, VerifiedPaymentResult(
            **binding.model_dump(), provider_event_id=f"demo_result_{payment.id}",
            status=body.outcome, amount=payment.amount, currency=payment.currency,
            paid_at=datetime.now(timezone.utc) if body.outcome == "succeeded" else None,
        ), manage_transaction=False,
    )
