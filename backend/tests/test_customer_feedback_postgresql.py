from decimal import Decimal
from uuid import uuid4

from sqlalchemy import select, text

from app.models.location import City, District
from app.models.order import Order
from app.models.vendor import Vendor
from app.models.vendor_service_area import VendorServiceArea
from test_admin_orders_postgresql import admin  # noqa: F401
from test_appointments_postgresql import pg_booking, pg_client  # noqa: F401
from test_facility_quotes_postgresql import checked, facility  # noqa: F401
from test_payments_postgresql import apply, begin, bind, decide_quote, provider_result
from test_transport_postgresql import pg_logistics, pg_sessions  # noqa: F401
from test_transport_tasks import headers


def test_complaint_resolves_once_and_notifies_only_its_customer(admin, pg_booking, pg_client):
    _, admin_token = admin
    order_id = pg_booking["orders"][0]
    customer = headers(pg_booking["customer"], "customer")
    other = headers(pg_booking["owner"], "customer")
    path = f"/api/orders/{order_id}/complaints"
    body = {"category": "pricing", "description": "Ayrıntıları öğrenmek istiyorum."}
    assert pg_client.post(path, headers=other, json=body).status_code == 404
    complaint = checked(pg_client.post(path, headers=customer, json=body), 201)
    assert complaint["status"] == "open"
    assert pg_client.get("/api/admin/complaints", headers=customer).status_code == 403
    assert checked(pg_client.get("/api/admin/complaints", headers=admin_token))["items"][0]["id"] == complaint["id"]
    edit = f"/api/admin/complaints/{complaint['id']}"
    payload = {"status": "resolved", "resolution": "Fiyat kalemleri incelendi."}
    assert pg_client.patch(edit, headers=admin_token, json={"status": "resolved"}).status_code == 422
    result = checked(pg_client.patch(edit, headers=admin_token, json=payload))
    assert result["resolved_at"] is not None
    assert checked(pg_client.patch(edit, headers=admin_token, json=payload)) == result
    assert pg_client.patch(edit, headers=admin_token, json={"status": "under_review"}).status_code == 409
    assert checked(pg_client.get(path, headers=customer))["items"] == [result]
    unread = checked(pg_client.get("/api/notifications", headers=customer, params={"unread": True}))["items"]
    complaint_notices = [item for item in unread if item["order_id"] == order_id and item["notification_type"] == "complaint"]
    assert len(complaint_notices) == 1
    mark = f"/api/notifications/{complaint_notices[0]['id']}/read"
    assert pg_client.put(mark, headers=other).status_code == 404
    read = checked(pg_client.put(mark, headers=customer))
    assert read["is_read"] and read["read_at"] is not None
    assert checked(pg_client.put(mark, headers=customer)) == read


def test_admin_finance_reads_verified_commission_and_filters_payouts(admin, facility, pg_client, pg_sessions):
    admin_id, admin_token = admin
    customer = headers(facility["customer"], "customer")
    commissions = "/api/admin/finance/commissions"
    payouts = "/api/admin/finance/payouts"
    assert pg_client.get(commissions, headers=customer).status_code == 403
    assert pg_client.get(payouts).status_code == 401
    with pg_sessions() as session:
        session.get(Vendor, facility["vendor"]).commission_rate = Decimal("10")
        session.commit()
    decide_quote(pg_client, facility)
    payment = bind(pg_sessions, begin(pg_sessions, facility))
    assert not checked(pg_client.get(commissions, headers=admin_token))["items"]
    apply(pg_sessions, provider_result(payment))
    page = checked(pg_client.get(commissions, headers=admin_token, params={"vendor_id": facility["vendor"]}))
    assert len(page["items"]) == 1
    line = page["items"][0]
    assert line["payment_id"] == payment.id
    assert Decimal(line["gross_amount"]) == Decimal("447.30")
    assert Decimal(line["commission_amount"]) == Decimal("44.73")
    assert Decimal(line["vendor_net_amount"]) == Decimal("402.57")
    with pg_sessions() as session:
        payout_id = session.scalar(text("""
            INSERT INTO vendor_payouts (vendor_id, provider, amount, requested_by)
            VALUES (:vendor_id, 'test_provider', 402.57, :admin_id)
            RETURNING id
        """), {"vendor_id": facility["vendor"], "admin_id": admin_id})
        session.commit()
    pending = checked(pg_client.get(payouts, headers=admin_token, params={"status": "pending"}))["items"]
    assert len(pending) == 1
    assert pending[0]["id"] == payout_id and Decimal(pending[0]["amount"]) == Decimal("402.57")
    assert checked(pg_client.get(payouts, headers=admin_token, params={"status": "succeeded"})) == {
        "items": [], "has_more": False,
    }


def test_public_vendor_rating_counts_and_filters_only_recorded_reviews(facility, pg_client, pg_sessions):
    vendor_id = facility["vendor"]
    order_id = facility["order"]
    detail = f"/api/vendors/{vendor_id}"
    customer = headers(facility["customer"], "customer")
    assert checked(pg_client.get(detail))["average_rating"] is None
    assert checked(pg_client.get(detail))["review_count"] == 0
    decide_quote(pg_client, facility)
    apply(pg_sessions, provider_result(bind(pg_sessions, begin(pg_sessions, facility))))
    with pg_sessions() as session:
        session.get(Order, order_id).status = "delivered"
        city = session.scalar(select(City).where(City.plate_code == "34"))
        if city is None:
            city = City(plate_code="34", name="İstanbul")
            session.add(city)
            session.flush()
        district = District(city_id=city.id, name="Puan testi " + uuid4().hex)
        session.add(district)
        session.flush()
        district_id = district.id
        session.add(VendorServiceArea(vendor_id=vendor_id, district_id=district_id))
        session.commit()
    checked(pg_client.post(f"/api/orders/{order_id}/review", headers=customer, json={"rating": 4}), 201)
    vendor = checked(pg_client.get(detail))
    assert vendor["average_rating"] == 4 and vendor["review_count"] == 1
    listed = checked(pg_client.get("/api/vendors/"))
    assert next(item for item in listed if item["id"] == vendor_id)["review_count"] == 1
    params = {"district_id": district_id, "sort_by": "average_rating", "sort_order": "desc"}
    assert checked(pg_client.get("/api/vendors/search", params=params | {"min_average_rating": 4}))["items"][0]["id"] == vendor_id
    assert checked(pg_client.get("/api/vendors/search", params=params | {"min_average_rating": 5}))["items"] == []
