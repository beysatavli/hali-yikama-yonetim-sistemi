from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timezone
from decimal import Decimal
from threading import Barrier
from uuid import uuid4

import pytest
from pydantic import ValidationError
from sqlalchemy import event, select
from sqlalchemy.engine import make_url

from app.demo_environment import is_demo_database
from app.models.order import Order
from app.models.payment import Payment, PaymentEvent
from app.schemas.payment import ProviderPaymentBinding, VerifiedPaymentResult
from app.services.order_policy_service import POLICY_VERSION
from app.services.payment_service import PaymentService
from test_appointments_postgresql import pg_booking, pg_client  # noqa: F401
from test_facility_quotes_postgresql import checked, draft, facility, inspect, line, send  # noqa: F401
from test_transport_postgresql import pg_logistics, pg_sessions  # noqa: F401
from test_transport_tasks import headers


def decide_quote(client, data, decision="accepted", **price):
    inspections = inspect(client, data)
    quote = draft(client, data)
    for inspection in inspections:
        checked(line(client, data, quote, inspection, **price), 201)
    checked(send(client, data, quote))
    return checked(client.post(
        f"/api/quotes/{quote['id']}/decision",
        headers=headers(data["customer"], "customer"),
        json={"decision": decision, **({"terms_version": POLICY_VERSION} if decision == "accepted" else {})},
    ))["decision"]


def with_payment_session(pg_sessions, operation, *args):
    with pg_sessions() as session:
        payment = operation(session, *args)
        session.refresh(payment)
        session.expunge(payment)
        return payment


def begin(pg_sessions, data, provider="payment_test"):
    return with_payment_session(pg_sessions, PaymentService.begin, data["customer"], data["order"], provider)


def bind(pg_sessions, payment):
    binding = ProviderPaymentBinding(
        provider=payment.provider, attempt_key=payment.idempotency_key,
        provider_payment_id=f"receipt_{payment.id}",
    )
    return with_payment_session(pg_sessions, PaymentService.bind_provider_payment, binding)


def provider_result(payment, status="succeeded", **changes):
    values = {
        "provider": payment.provider, "attempt_key": payment.idempotency_key,
        "provider_payment_id": payment.provider_payment_id, "provider_event_id": uuid4().hex,
        "status": status, "amount": payment.amount, "currency": payment.currency,
        "paid_at": datetime.now(timezone.utc) if status == "succeeded" else None,
    }
    return VerifiedPaymentResult(**(values | changes))


def apply(pg_sessions, result):
    return with_payment_session(pg_sessions, PaymentService.apply_verified_result, result)


def order_status(pg_sessions, order_id):
    with pg_sessions() as session:
        return session.get(Order, order_id).status


def test_demo_payment_database_guard_requires_explicit_local_demo(monkeypatch):
    local = make_url("postgresql+psycopg://demo_user@127.0.0.1:55484/hali_yikama_demo")
    monkeypatch.setenv("DEMO_DB_PORT", "55484")
    monkeypatch.delenv("DEMO_MODE", raising=False)
    assert not is_demo_database(local)
    monkeypatch.setenv("DEMO_MODE", "1")
    assert is_demo_database(local)
    assert not is_demo_database(local.set(database="hali_yikama"))
    assert not is_demo_database(local.set(host="db.example.test"))
    assert not is_demo_database(local.set(port=5432))
    assert not is_demo_database(local.set(query={"host": "db.example.test"}))


def test_demo_payment_uses_quote_is_private_and_retries_safely(facility, pg_client, pg_sessions, monkeypatch):
    data = facility
    customer = headers(data["customer"], "customer")
    path = f"/api/orders/{data['order']}/payment/demo"
    failure = {"idempotency_key": str(uuid4()), "outcome": "failed"}
    assert pg_client.post(path, headers=customer, json=failure).status_code == 404
    monkeypatch.setattr("app.routes.orders.is_demo_database", lambda url: True)
    assert pg_client.post(path, headers=customer, json=failure).status_code == 409
    decide_quote(pg_client, data)
    assert pg_client.post(path, headers=headers(data["owner"], "customer"), json=failure).status_code == 404
    assert pg_client.post(path, headers=customer, json=failure | {"amount": "0.01"}).status_code == 422
    for _ in range(2):
        result = checked(pg_client.post(path, headers=customer, json=failure))
        assert result["status"] == "failed" and result["amount"] == "447.30"
    assert order_status(pg_sessions, data["order"]) == "awaiting_payment"
    assert pg_client.post(path, headers=customer, json=failure | {"outcome": "succeeded"}).status_code == 409
    success = {"idempotency_key": str(uuid4()), "outcome": "succeeded"}
    first, second = in_parallel(lambda: checked(pg_client.post(path, headers=customer, json=success)))
    assert first == second
    assert first["status"] == "succeeded" and first["paid_at"]
    assert order_status(pg_sessions, data["order"]) == "paid"
    assert pg_client.post(path, headers=customer, json=success | {"idempotency_key": str(uuid4())}).status_code == 409
    with pg_sessions() as session:
        rows = session.scalars(select(Payment).where(Payment.order_id == data["order"]).order_by(Payment.id)).all()
        assert [row.status for row in rows] == ["failed", "succeeded"]
        events = session.scalars(select(PaymentEvent).where(PaymentEvent.payment_id.in_([row.id for row in rows]))).all()
        assert len(events) == 2 and all(event.signature_verified and event.status == "processed" for event in events)


def in_parallel(operation):
    at_start = Barrier(2)

    def run():
        at_start.wait(timeout=5)
        return operation()

    with ThreadPoolExecutor(max_workers=2) as executor:
        attempts = [executor.submit(run) for _ in range(2)]
        return [attempt.result(timeout=15) for attempt in attempts]


def test_payment_uses_accepted_amount_and_status_is_only_visible_to_owner(facility, pg_client, pg_sessions):
    customer = headers(facility["customer"], "customer")
    path = f"/api/orders/{facility['order']}/payment"
    assert pg_client.get(path, headers=customer).status_code == 404
    with pytest.raises(ValueError, match="ödeme beklemiyor"):
        begin(pg_sessions, facility)

    decision = decide_quote(pg_client, facility)
    pending = begin(pg_sessions, facility)
    assert pending.quote_decision_id == decision["id"]
    assert pending.amount == Decimal("447.30")
    assert pending.status == "pending"
    assert begin(pg_sessions, facility).idempotency_key == pending.idempotency_key
    with pytest.raises(ValueError, match="mutabakatı"):
        begin(pg_sessions, facility, "another_provider")
    with pytest.raises(LookupError):
        begin(pg_sessions, facility | {"customer": facility["owner"]})
    assert pg_client.get(path).status_code == 401
    assert pg_client.get(path, headers=headers(facility["owner"], "customer")).status_code == 404
    assert pg_client.get(path, headers=headers(facility["owner"], "vendor_owner")).status_code == 403
    response = pg_client.get(path, headers=customer)
    assert response.headers["Cache-Control"] == "no-store"
    assert checked(response) == {
        "amount": "447.30", "currency": "TRY", "status": "pending", "paid_at": None,
    }
    assert pg_client.post(path, headers=customer, json={"status": "succeeded"}).status_code == 405
    assert pg_client.patch(
        f"/api/orders/{facility['order']}/status?new_status=paid",
        headers=headers(facility["owner"], "vendor_owner"),
    ).status_code == 422


@pytest.mark.parametrize("decision,price,match", [
    ("rejected", {}, "ödeme beklemiyor"),
    ("accepted", {"unit_price": "0.00"}, "pozitif tutarlı"),
])
def test_rejected_and_zero_value_quotes_cannot_be_charged(facility, pg_client, pg_sessions, decision, price, match):
    decide_quote(pg_client, facility, decision, **price)
    with pytest.raises(ValueError, match=match):
        begin(pg_sessions, facility)
    with pg_sessions() as session:
        assert session.scalar(select(Payment.id).where(Payment.order_id == facility["order"])) is None


def test_existing_quote_acceptance_needs_separate_customer_terms_before_payment(facility, pg_client, pg_sessions):
    data, client = facility, pg_client
    inspections = inspect(client, data)
    quote = draft(client, data)
    for inspection in inspections:
        checked(line(client, data, quote, inspection), 201)
    checked(send(client, data, quote))
    order_path = f"/api/orders/{data['order']}"
    customer = headers(data["customer"], "customer")
    checked(client.post(f"/api/quotes/{quote['id']}/decision", headers=customer, json={"decision": "accepted"}))
    with pytest.raises(ValueError, match="hizmet koşullarını"):
        begin(pg_sessions, data)
    assert client.put(order_path + "/terms-acceptance", headers=customer, json={"version": "old"}).status_code == 409
    for _ in range(2):
        assert client.put(order_path + "/terms-acceptance", headers=customer, json={"version": POLICY_VERSION}).status_code == 204
    assert checked(client.get(order_path + "/policies", headers=customer))["terms"]["accepted"]
    assert begin(pg_sessions, data).status == "pending"


def test_parallel_attempts_and_result_replays_keep_one_payment_and_event(facility, pg_client, pg_sessions):
    decide_quote(pg_client, facility)
    first, second = in_parallel(lambda: begin(pg_sessions, facility))
    assert (first.id, first.idempotency_key) == (second.id, second.idempotency_key)
    processing = bind(pg_sessions, first)
    result = provider_result(processing)
    confirmations = in_parallel(lambda: apply(pg_sessions, result))
    assert all(row.status == "succeeded" and row.paid_at == result.paid_at for row in confirmations)

    owner = headers(facility["owner"], "vendor_owner")
    checked(pg_client.patch(f"/api/orders/{facility['order']}/status?new_status=washing", headers=owner))
    assert apply(pg_sessions, result).verified_at == confirmations[0].verified_at
    # Providers can issue a second event for the same final charge.
    assert apply(pg_sessions, result.model_copy(update={"provider_event_id": uuid4().hex})).verified_at == confirmations[0].verified_at
    assert order_status(pg_sessions, facility["order"]) == "washing"
    with pg_sessions() as session:
        payments = session.scalars(select(Payment).where(Payment.order_id == facility["order"])).all()
        assert len(payments) == 1
        events = session.scalars(select(PaymentEvent).where(PaymentEvent.payment_id == first.id)).all()
        assert len(events) == 2
        for row in events:
            assert row.status == "processed" and row.signature_verified
            assert row.payload == {
                "amount": "447.30", "currency": "TRY",
                "paid_at": result.paid_at.isoformat(),
            }


def test_provider_binding_and_amount_currency_are_required(facility, pg_client, pg_sessions):
    decide_quote(pg_client, facility)
    pending = begin(pg_sessions, facility)
    with pytest.raises(ValueError, match="eşleşmiyor"):
        apply(pg_sessions, provider_result(pending, provider_payment_id="unbound_receipt"))
    processing = bind(pg_sessions, pending)
    assert bind(pg_sessions, pending).status == "processing"
    with pytest.raises(ValueError, match="eşleşmiyor"):
        with_payment_session(pg_sessions, PaymentService.bind_provider_payment, ProviderPaymentBinding(
            provider=processing.provider, attempt_key=processing.idempotency_key,
            provider_payment_id="wrong_receipt",
        ))
    for mismatch in [
        {"provider_payment_id": "wrong_receipt"},
        {"amount": Decimal("447.29")},
        {"currency": "USD"},
    ]:
        with pytest.raises(ValueError, match="eşleşmiyor"):
            apply(pg_sessions, provider_result(processing, **mismatch))
    with pytest.raises(LookupError):
        apply(pg_sessions, provider_result(processing, provider="another_provider"))
    with pytest.raises(LookupError):
        apply(pg_sessions, provider_result(processing, attempt_key=uuid4()))
    with pytest.raises(ValidationError):
        provider_result(processing, amount=447.30)
    assert order_status(pg_sessions, facility["order"]) == "awaiting_payment"
    with pg_sessions() as session:
        assert session.scalar(select(PaymentEvent.id).where(PaymentEvent.payment_id == pending.id)) is None


@pytest.mark.parametrize("outcome", ["failed", "cancelled"])
def test_retry_gets_new_key_and_late_conflicts_cannot_change_old_attempt(facility, pg_client, pg_sessions, outcome):
    decide_quote(pg_client, facility)
    first = bind(pg_sessions, begin(pg_sessions, facility))
    final = provider_result(first, status=outcome)
    assert apply(pg_sessions, final).status == outcome
    assert order_status(pg_sessions, facility["order"]) == "awaiting_payment"
    retry = bind(pg_sessions, begin(pg_sessions, facility))
    assert retry.idempotency_key != first.idempotency_key

    with pytest.raises(ValueError, match="çelişiyor"):
        apply(pg_sessions, provider_result(first))
    with pytest.raises(ValueError, match="daha önce kullanılmış"):
        apply(pg_sessions, provider_result(retry, provider_event_id=final.provider_event_id))
    assert apply(pg_sessions, final).status == outcome
    assert apply(pg_sessions, provider_result(retry)).status == "succeeded"
    assert order_status(pg_sessions, facility["order"]) == "paid"
    with pg_sessions() as session:
        assert session.scalars(select(PaymentEvent.status).where(PaymentEvent.payment_id == first.id)).all() == ["processed"]


def test_result_rolls_back_payment_order_and_event_together(facility, pg_client, pg_sessions):
    decide_quote(pg_client, facility)
    processing = bind(pg_sessions, begin(pg_sessions, facility))
    result = provider_result(processing)
    with pg_sessions() as session:
        @event.listens_for(session, "after_flush_postexec")
        def lose_transaction(_session, _flush_context):
            raise RuntimeError("Simulated failure after writing the result")

        with pytest.raises(RuntimeError, match="Simulated failure"):
            PaymentService.apply_verified_result(session, result)
    with pg_sessions() as session:
        assert session.get(Payment, processing.id).status == "processing"
        assert session.get(Order, facility["order"]).status == "awaiting_payment"
        assert session.scalar(select(PaymentEvent.id).where(PaymentEvent.payment_id == processing.id)) is None
    assert apply(pg_sessions, result).status == "succeeded"
