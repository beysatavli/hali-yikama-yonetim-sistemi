from decimal import Decimal
from io import BytesIO
from uuid import UUID, uuid4

from PIL import Image
from sqlalchemy import select, text

from app.models.admin_audit_log import AdminAuditLog
from app.models.customer_feedback import VendorReview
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


def test_review_reply_report_and_moderation_control_public_ratings(admin, facility, pg_client, pg_sessions):
    admin_id, admin_token = admin
    vendor_id = facility["vendor"]
    order_id = facility["order"]
    detail = f"/api/vendors/{vendor_id}"
    customer = headers(facility["customer"], "customer")
    owner = headers(facility["owner"], "vendor_owner")
    courier = headers(facility["courier"], "courier")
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
    review = checked(pg_client.post(f"/api/orders/{order_id}/review", headers=customer, json={
        "rating": 4, "review_text": "Teslimat sorunsuzdu.",
    }), 201)
    review_id = review["id"]
    reviews = detail + "/reviews"
    reply_path = f"{reviews}/{review_id}/reply"
    reports = f"{reviews}/{review_id}/reports"
    moderation = f"/api/admin/reviews/{review_id}/moderation"
    admin_reports = "/api/admin/review-reports"

    initial = checked(pg_client.get(reviews))["items"][0]
    assert initial["reply"] is None
    assert initial["criterion_ratings"] == [] and initial["photos"] == []
    assert "order_id" not in initial and "customer_id" not in initial
    assert pg_client.put(reply_path, headers=customer, json={"body": "Teşekkürler."}).status_code == 403
    assert pg_client.put(reply_path, headers=courier, json={"body": "Teşekkürler."}).status_code == 403
    assert pg_client.put(reply_path, headers=owner, json={"body": " "}).status_code == 422
    first_reply = checked(pg_client.put(reply_path, headers=owner, json={"body": "Teşekkürler."}))
    edited_reply = {"body": "Yorumunuz için teşekkür ederiz."}
    reply = checked(pg_client.put(reply_path, headers=owner, json=edited_reply))
    assert reply["created_at"] == first_reply["created_at"]
    assert reply["body"] == edited_reply["body"] and "author_user_id" not in reply
    assert checked(pg_client.put(reply_path, headers=owner, json=edited_reply)) == reply
    assert checked(pg_client.get(reviews))["items"] == [initial | {"reply": reply}]

    vendor = checked(pg_client.get(detail))
    assert vendor["average_rating"] == 4 and vendor["review_count"] == 1
    listed = checked(pg_client.get("/api/vendors/"))
    assert next(item for item in listed if item["id"] == vendor_id)["review_count"] == 1
    params = {"district_id": district_id, "sort_by": "average_rating", "sort_order": "desc"}
    assert checked(pg_client.get("/api/vendors/search", params=params | {"min_average_rating": 4}))["items"][0]["id"] == vendor_id
    assert checked(pg_client.get("/api/vendors/search", params=params | {"min_average_rating": 5}))["items"] == []

    report_body = {"reason": "Kişisel veri içerdiğini düşünüyorum."}
    assert pg_client.post(reports, json=report_body).status_code == 401
    report = checked(pg_client.post(reports, headers=customer, json=report_body), 201)
    assert report["status"] == "pending" and "reporter_user_id" not in report
    assert checked(pg_client.post(reports, headers=customer, json=report_body), 201) == report
    assert pg_client.post(reports, headers=customer, json={"reason": "Farklı gerekçe."}).status_code == 409
    assert pg_client.get(admin_reports, headers=owner).status_code == 403
    queued = checked(pg_client.get(admin_reports, headers=admin_token, params={
        "review_id": review_id, "status": "pending",
    }))["items"]
    assert len(queued) == 1 and queued[0]["reason"] == report_body["reason"]
    assert checked(pg_client.get(reviews))["items"] == [initial | {"reply": reply}]

    hidden = {"hidden": True, "reason": "Yayımdan geçici olarak kaldırıldı."}
    assert pg_client.patch(moderation, headers=owner, json=hidden).status_code == 403
    hide_response = pg_client.patch(moderation, headers=admin_token, json=hidden)
    hidden_state = checked(hide_response)
    assert hidden_state["hidden"] is True and hidden_state["moderated_by"] == admin_id
    assert checked(pg_client.patch(moderation, headers=admin_token, json=hidden)) == hidden_state
    assert checked(pg_client.get(reviews)) == {"items": [], "has_more": False}
    assert checked(pg_client.get(detail))["average_rating"] is None
    listed = checked(pg_client.get("/api/vendors/"))
    assert next(item for item in listed if item["id"] == vendor_id)["review_count"] == 0
    assert checked(pg_client.get("/api/vendors/search", params=params | {"min_average_rating": 4}))["items"] == []
    assert pg_client.post(reports, headers=courier, json=report_body).status_code == 404
    assert checked(pg_client.post(reports, headers=customer, json=report_body), 201) == report
    hidden_reviews = checked(pg_client.get("/api/admin/reviews", headers=admin_token, params={"hidden": True}))["items"]
    hidden_review = next(item for item in hidden_reviews if item["id"] == review_id)
    assert hidden_review["moderation"] == hidden_state and hidden_review["reply"] == reply

    resolve = f"{admin_reports}/{report['id']}"
    resolution = {"status": "dismissed", "resolution": "Kişisel veri bulunmadı."}
    close_response = pg_client.patch(resolve, headers=admin_token, json=resolution)
    closed = checked(close_response)
    assert closed["resolved_by"] == admin_id and closed["resolved_at"] is not None
    assert checked(pg_client.patch(resolve, headers=admin_token, json=resolution)) == closed
    assert pg_client.patch(resolve, headers=admin_token, json=resolution | {"status": "resolved"}).status_code == 409
    assert checked(pg_client.get(admin_reports, headers=admin_token, params={
        "review_id": review_id, "status": "pending",
    }))["items"] == []
    assert checked(pg_client.get(reviews))["items"] == []

    restore_response = pg_client.patch(moderation, headers=admin_token, json={"hidden": False, "reason": "İnceleme tamamlandı."})
    assert checked(restore_response)["hidden"] is False
    assert checked(pg_client.get(reviews))["items"] == [initial | {"reply": reply}]
    assert checked(pg_client.get(detail))["review_count"] == 1
    with pg_sessions() as session:
        original = session.get(VendorReview, review_id)
        assert original.rating == review["rating"] and original.review_text == review["review_text"]
        audit = session.scalars(select(AdminAuditLog).where(AdminAuditLog.actor_user_id == admin_id).order_by(
            AdminAuditLog.id,
        )).all()
        assert [row.action_type for row in audit] == ["review_moderated", "review_report_closed", "review_moderated"]
        assert [row.request_id for row in audit] == [
            UUID(response.headers["X-Request-ID"]) for response in (hide_response, close_response, restore_response)
        ]


def review_image(color: str) -> bytes:
    output = BytesIO()
    exif = Image.Exif()
    exif[270] = "Bilgi yayınlanmamalı"
    Image.new("RGB", (16, 12), color).save(output, "JPEG", exif=exif)
    return output.getvalue()


def test_review_criteria_and_photo_publication_follow_moderation(
    admin, facility, pg_client, pg_sessions, monkeypatch, tmp_path,
):
    monkeypatch.setenv("MEDIA_ROOT", str(tmp_path))
    _, admin_token = admin
    customer = headers(facility["customer"], "customer")
    other = headers(facility["owner"], "customer")
    order_id = facility["order"]
    review_path = f"/api/orders/{order_id}/review"
    upload_path = review_path + "/photos"
    public_list = f"/api/vendors/{facility['vendor']}/reviews"
    scores = [{"criterion": "staff", "rating": 4}, {"criterion": "cleaning_quality", "rating": 5}]
    review_data = {"rating": 4, "review_text": "Halı temiz geldi.", "criterion_ratings": scores}

    def upload(color, account=customer):
        return pg_client.post(upload_path, headers=account, files={
            "file": ("evde-cekilen.jpg", review_image(color), "image/jpeg"),
        })

    assert pg_client.post(review_path, headers=customer, json=review_data).status_code == 409
    assert upload("red").status_code == 404
    decide_quote(pg_client, facility)
    apply(pg_sessions, provider_result(bind(pg_sessions, begin(pg_sessions, facility))))
    with pg_sessions.begin() as session:
        session.get(Order, order_id).status = "delivered"

    for invalid in (
        [scores[0], scores[0]], [{"criterion": "unknown", "rating": 4}],
        [{"criterion": "staff", "rating": True}], [{"criterion": "staff", "rating": 6}],
    ):
        invalid_review = review_data | {"criterion_ratings": invalid}
        assert pg_client.post(review_path, headers=customer, json=invalid_review).status_code == 422
    assert pg_client.post(review_path, headers=other, json=review_data).status_code == 404
    review = checked(pg_client.post(review_path, headers=customer, json=review_data), 201)
    assert review["criterion_ratings"] == scores[::-1] and review["photos"] == []
    same_review = review_data | {"criterion_ratings": scores[::-1]}
    assert checked(pg_client.post(review_path, headers=customer, json=same_review), 201) == review
    changed = review_data | {"criterion_ratings": [scores[0] | {"rating": 3}]}
    assert pg_client.post(review_path, headers=customer, json=changed).status_code == 409

    assert pg_client.post(upload_path).status_code == 401
    assert upload("red", other).status_code == 404
    assert pg_client.post(upload_path, headers=customer, files={"file": ("bad.jpg", b"bad", "image/jpeg")}).status_code == 422
    photo = checked(upload("red"), 201)
    assert checked(upload("red")) == photo
    assert set(photo) == {"id", "content_url"}
    content = pg_client.get(photo["content_url"])
    assert content.status_code == 200 and content.headers["content-type"] == "image/jpeg"
    assert content.headers["cache-control"] == "private, no-store"
    with Image.open(BytesIO(content.content)) as image:
        assert image.size == (16, 12) and not image.getexif()

    for color in ("blue", "green", "yellow", "black"):
        checked(upload(color), 201)
    assert upload("white").status_code == 409
    assert checked(upload("red")) == photo
    assert len(list((tmp_path / "review-photos").glob("*.jpg"))) == 5
    public = next(item for item in checked(pg_client.get(public_list))["items"] if item["id"] == review["id"])
    assert public["criterion_ratings"] == review["criterion_ratings"]
    assert len(public["photos"]) == 5 and public["photos"][0] == photo
    assert "customer_id" not in public and "order_id" not in public

    moderation = f"/api/admin/reviews/{review['id']}/moderation"
    checked(pg_client.patch(moderation, headers=admin_token, json={"hidden": True, "reason": "Yorum incelemede."}))
    assert all(item["id"] != review["id"] for item in checked(pg_client.get(public_list))["items"])
    assert pg_client.get(photo["content_url"]).status_code == 404
    assert upload("white").status_code == 409
    admin_content = f"/api/admin/review-photos/{photo['id']}/content"
    assert pg_client.get(admin_content, headers=customer).status_code == 403
    assert pg_client.get(admin_content, headers=admin_token).content == content.content
    admin_list = checked(pg_client.get("/api/admin/reviews", headers=admin_token, params={"hidden": True}))
    assert next(item for item in admin_list["items"] if item["id"] == review["id"])["photos"][0] == photo
    checked(pg_client.patch(moderation, headers=admin_token, json={"hidden": False, "reason": "İnceleme tamamlandı."}))
    assert pg_client.get(photo["content_url"]).status_code == 200
