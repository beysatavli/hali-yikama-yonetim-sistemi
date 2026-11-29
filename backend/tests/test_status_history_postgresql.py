from decimal import Decimal

from sqlalchemy import text

from app.models.payment import Refund
from test_admin_orders_postgresql import admin  # noqa: F401
from test_appointments_postgresql import pg_booking, pg_client  # noqa: F401
from test_evidence_postgresql import image_bytes, media_store, set_status, upload  # noqa: F401
from test_facility_quotes_postgresql import checked, facility  # noqa: F401
from test_payments_postgresql import apply, begin, bind, decide_quote, provider_result
from test_transport_postgresql import pg_logistics, pg_sessions  # noqa: F401
from test_transport_tasks import headers


def test_admin_timeline_and_customer_order_history_scope_live_evidence(admin, facility, pg_client, pg_sessions, media_store):
    _, admin_token = admin
    order_id, other_id = facility["orders"]
    customer = headers(facility["customer"], "customer")
    vendor = headers(facility["owner"], "vendor_owner")
    path = f"/api/orders/{order_id}"
    timeline_path = f"/api/admin/orders/{order_id}/timeline"
    set_status(pg_sessions, facility, "pending")
    photo = checked(upload(pg_client, facility), 201)
    photo_path = f"/api/admin/orders/{order_id}/photos/{photo['id']}/content"
    set_status(pg_sessions, facility, "picked_up")
    decide_quote(pg_client, facility)
    complaint = checked(pg_client.post(path + "/complaints", headers=customer, json={
        "category": "pricing", "description": "Kurgusal fiyat incelemesi.",
    }), 201)
    checked(pg_client.patch(f"/api/admin/complaints/{complaint['id']}", headers=admin_token, json={
        "status": "resolved", "resolution": "İnceleme tamamlandı.",
    }))

    response = pg_client.get(path + "/history", headers=customer, params={"limit": 1})
    assert response.headers["Cache-Control"] == "no-store"
    first = checked(response)
    assert first["has_more"] and first["items"][0]["new_status"] == "awaiting_payment"
    second = checked(pg_client.get(path + "/history", headers=customer, params={"offset": 1, "limit": 1}))
    assert second["items"][0]["id"] != first["items"][0]["id"]
    assert pg_client.get(path + "/history", headers=headers(facility["owner"], "customer")).status_code == 404
    assert pg_client.get(timeline_path, headers=vendor).status_code == 403
    assert pg_client.get(photo_path, headers=customer).status_code == 403
    assert pg_client.get(f"/api/admin/orders/{other_id}/photos/{photo['id']}/content", headers=admin_token).status_code == 404
    downloaded = pg_client.get(photo_path, headers=admin_token)
    assert downloaded.status_code == 200 and downloaded.content == image_bytes()
    assert downloaded.headers["X-Content-Type-Options"] == "nosniff"
    assert downloaded.headers["Cache-Control"] == "private, no-store"

    response = pg_client.get(timeline_path, headers=admin_token, params={"limit": 100})
    assert response.headers["Cache-Control"] == "no-store"
    events = checked(response)["items"]
    assert len({(event["kind"], event["event_id"]) for event in events}) == len(events)
    assert [event["occurred_at"] for event in events] == sorted(
        (event["occurred_at"] for event in events), reverse=True,
    )
    assert next(event for event in events if event["kind"] == "photo")["reference_id"] == photo["id"]
    assert next(event for event in events if event["kind"] == "inspection")["details"]["sqm"] == "6.300000"
    declarations = {event["order_item_id"]: event["details"] for event in events
                    if event["kind"] == "customer_declaration"}
    assert set(declarations) == set(facility["items"])
    assert declarations[facility["items"][0]]["name"] == "Salon"
    assert declarations[facility["items"][0]]["sqm"] == "6.000000"
    assert next(event for event in events if event["kind"] == "complaint_status")["previous_status"] == "open"
    assert pg_client.get("/api/admin/orders/9999999999/timeline", headers=admin_token).status_code == 404


def test_financial_history_reads_lifecycle_without_exposing_provider_fields(admin, facility, pg_client, pg_sessions):
    admin_id, admin_token = admin
    customer = headers(facility["customer"], "customer")
    order_id = facility["order"]
    decide_quote(pg_client, facility)
    payment = bind(pg_sessions, begin(pg_sessions, facility))
    apply(pg_sessions, provider_result(payment))
    with pg_sessions() as session:
        refund = Refund(payment_id=payment.id, requested_by=admin_id, amount=Decimal("50.00"), reason="Test iadesi")
        session.add(refund)
        session.flush()
        refund_id = refund.id
        refund.status = "processing"
        payout_id = session.scalar(text("""
            INSERT INTO vendor_payouts (vendor_id, provider, amount, requested_by)
            SELECT vendor_id, 'test_provider', vendor_net_amount, :admin_id
            FROM vendor_commissions WHERE payment_id = :payment_id RETURNING id
        """), {"payment_id": payment.id, "admin_id": admin_id})
        session.execute(text("""
            INSERT INTO vendor_payout_items (payout_id, commission_id, amount)
            SELECT :payout_id, id, vendor_net_amount FROM vendor_commissions WHERE payment_id = :payment_id
        """), {"payout_id": payout_id, "payment_id": payment.id})
        session.execute(text("UPDATE vendor_payouts SET status = 'processing' WHERE id = :id"), {"id": payout_id})
        session.commit()
    paths = {
        f"/api/admin/payments/{payment.id}/history": ["succeeded", "processing", "pending"],
        f"/api/admin/refunds/{refund_id}/history": ["processing", "pending"],
        f"/api/admin/finance/payouts/{payout_id}/history": ["processing", "pending"],
    }
    for path, expected in paths.items():
        assert pg_client.get(path, headers=customer).status_code == 403
        response = pg_client.get(path, headers=admin_token)
        assert response.headers["Cache-Control"] == "no-store"
        events = checked(response)["items"]
        assert [event["new_status"] for event in events] == expected
        assert set(events[0]) == {"id", "old_status", "new_status", "changed_at"}
    assert pg_client.get("/api/admin/payments/99999999/history", headers=admin_token).status_code == 404
    events = checked(pg_client.get(f"/api/admin/orders/{order_id}/timeline", headers=admin_token,
                                   params={"limit": 100}))["items"]
    assert any(event["kind"] == "payment" and event["status"] == "verified" for event in events)
    assert any(event["kind"] == "refund_status" and event["reference_id"] == refund_id for event in events)
