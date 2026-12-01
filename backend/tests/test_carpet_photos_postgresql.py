from datetime import datetime
from types import SimpleNamespace
from uuid import uuid4

import psycopg
import pytest
from sqlalchemy import func, select, text
from sqlalchemy.exc import DBAPIError

from app.models.carpet_analysis import CarpetAnalysis, CarpetProfileVersion
from app.models.evidence import CarpetMediaConsent, CarpetPhoto, MediaFile
from app.models.order import Order
from app.models.order_item import OrderItem
from app.models.role import Role
from app.models.user import User
from app.scripts.bootstrap_demo import CARPET_PROFILE_MEDIA_SQL, schema_files
from app.schemas.carpet_analysis import FindingResult
from app.services import carpet_analysis_service
from app.services.carpet_analysis_provider import AnalysisFailed
from app.services.order_policy_service import POLICY_VERSION
from test_appointments_postgresql import pg_booking, pg_client  # noqa: F401
from test_evidence_postgresql import image_bytes, media_store, offer, set_status, upload  # noqa: F401
from test_facility_quotes_postgresql import checked, facility, inspect  # noqa: F401
from test_order_estimates_postgresql import checkout, submit  # noqa: F401
from test_transport_postgresql import pg_logistics, pg_sessions  # noqa: F401
from test_transport_tasks import headers
from test_vendor_discovery_postgresql import discovery  # noqa: F401


def test_carpet_photo_round_trip_without_order(pg_client, pg_sessions, media_store):
    with pg_sessions() as session:
        role = session.scalar(select(Role).where(Role.code == "customer"))
        customers = [
            User(full_name="Fotoğraf Testi", phone_number=uuid4().hex[:20], password_hash="unused", roles=[role])
            for _ in range(2)
        ]
        session.add_all(customers)
        session.flush()
        customer_id, stranger_id = (user.id for user in customers)
        session.commit()

    customer = headers(customer_id, "customer")
    stranger = headers(stranger_id, "customer")
    carpet = checked(pg_client.post("/api/carpets/", headers=customer, json={"name": "Salon"}), 201)
    base = f"/api/evidence/carpet/{carpet['id']}"
    photos = base + "/photos"
    consent_path = base + "/photo-consent"
    data = {"caption": "Salon halısı", "captured_at": "2026-12-01T12:00:00+03:00"}
    file = {"file": ("salon.png", image_bytes(), "image/png")}

    assert pg_client.post(photos, files=file).status_code == 401
    assert pg_client.post(photos, headers=stranger, files=file).status_code == 404
    assert pg_client.get(photos, headers=stranger).status_code == 404
    assert pg_client.get(consent_path, headers=stranger).status_code == 404
    assert checked(pg_client.get(photos, headers=customer)) == []
    consent = checked(pg_client.get(consent_path, headers=customer))
    assert consent["decision"] is None and consent["consent_text"]
    grant = {"decision": "granted", "consent_version": consent["consent_version"]}
    assert pg_client.put(consent_path, headers=stranger, json=grant).status_code == 404
    assert pg_client.put(consent_path, headers=customer, json={**grant, "consent_version": "old"}).status_code == 409
    assert pg_client.post(photos, headers=customer, files=file).status_code == 403
    assert not media_store.root.exists()
    granted = checked(pg_client.put(consent_path, headers=customer, json=grant))
    assert granted["decision"] == "granted" and granted["recorded_at"]
    assert checked(pg_client.put(consent_path, headers=customer, json=grant)) == granted
    assert pg_client.post(photos, headers=customer,
                          files={"file": ("broken.png", b"broken", "image/png")}).status_code == 422

    photo = checked(pg_client.post(photos, headers=customer, files=file, data=data), 201)
    assert (photo["carpet_id"], photo["order_item_id"], photo["phase"]) == (carpet["id"], None, "customer")
    assert datetime.fromisoformat(photo["captured_at"]) == datetime.fromisoformat(data["captured_at"])
    assert checked(pg_client.post(photos, headers=customer, files=file, data=data), 201) == photo
    assert checked(pg_client.get(photos, headers=customer)) == [photo]
    content = pg_client.get(photo["content_url"], headers=customer)
    assert content.status_code == 200 and content.content == image_bytes()
    assert content.headers["cache-control"] == "private, no-store"
    assert pg_client.get(photo["content_url"], headers=stranger).status_code == 404
    assert checked(pg_client.get(f"/api/evidence/photos/{photo['id']}/analyses", headers=customer)) == {
        "items": [], "has_more": False,
    }
    assert pg_client.post(f"/api/evidence/photos/{photo['id']}/links",
                          headers=customer, json={"stain_id": 1}).status_code == 404

    withdrawn = checked(pg_client.put(consent_path, headers=customer, json={**grant, "decision": "withdrawn"}))
    assert withdrawn["decision"] == "withdrawn"
    assert pg_client.post(photos, headers=customer, files=file).status_code == 403
    assert pg_client.get(photo["content_url"], headers=customer).status_code == 200

    with pg_sessions() as session:
        assert session.scalar(select(func.count(Order.id)).where(Order.customer_id == customer_id)) == 0
        assert session.scalar(select(func.count(CarpetPhoto.id)).where(CarpetPhoto.carpet_id == carpet["id"])) == 1
        assert session.scalars(select(CarpetMediaConsent.decision).where(
            CarpetMediaConsent.carpet_id == carpet["id"],
        ).order_by(CarpetMediaConsent.id)).all() == ["granted", "withdrawn"]
    assert len(list(media_store.root.iterdir())) == 1


def test_carpet_and_order_photos_keep_their_own_access(facility, pg_sessions, pg_client, media_store):
    data = facility
    set_status(pg_sessions, data, "pending")
    item_id = data["items"][0]
    with pg_sessions() as session:
        carpet_id = session.get(OrderItem, item_id).carpet_id
    customer = headers(data["customer"], "customer")
    vendor = headers(data["owner"], "vendor_owner")
    base = f"/api/evidence/carpet/{carpet_id}"
    order_photo = checked(upload(pg_client, data), 201)
    consent = checked(pg_client.get(base + "/photo-consent", headers=customer))
    checked(pg_client.put(base + "/photo-consent", headers=customer, json={
        "decision": "granted", "consent_version": consent["consent_version"],
    }))
    photo = checked(pg_client.post(base + "/photos", headers=customer, files={
        "file": ("salon.png", image_bytes(), "image/png"),
    }), 201)
    assert order_photo["id"] != photo["id"]
    order_evidence = checked(pg_client.get(f"/api/evidence/order-item/{item_id}", headers=vendor))
    assert order_evidence["photos"] == [order_photo]
    assert pg_client.get(order_photo["content_url"], headers=vendor).status_code == 200
    assert pg_client.get(photo["content_url"], headers=vendor).status_code == 404
    assert checked(pg_client.get(base + "/photos", headers=customer)) == [photo]


def test_preorder_ai_requires_separate_consent_and_saves_customer_corrections(
    checkout, pg_sessions, pg_client, media_store, monkeypatch,
):
    customer = headers(checkout["customer"], "customer")
    vendor = headers(checkout["owner"], "vendor_owner")
    card = checked(pg_client.post("/api/carpets/", headers=customer, json={
        "name": "Yemek odası", "color": "Mavi", "description": "Saçaklı",
    }), 201)
    other_card = checked(pg_client.post("/api/carpets/", headers=customer, json={"name": "Koridor"}), 201)
    base = f"/api/evidence/carpet/{card['id']}"
    grant = {"decision": "granted", "consent_version": "1"}
    checked(pg_client.put(base + "/photo-consent", headers=customer, json=grant))
    photo = checked(pg_client.post(base + "/photos", headers=customer, files={
        "file": ("carpet.png", image_bytes(), "image/png"),
    }), 201)
    path = f"/api/evidence/photos/{photo['id']}/analyses"
    consent = base + "/ai-consent"
    calls = []

    def analyze(content):
        assert content.startswith(b"\xff\xd8")
        calls.append(content)
        if len(calls) == 1:
            raise AnalysisFailed("Analiz hizmeti geçici olarak kullanılamıyor.")
        return FindingResult.model_validate({
            "image_usable": True, "findings": [{"kind": "stain", "label": "Silinmiş iz", "confidence": 0.6}],
            "texture": {"label": "Kısa havlı"},
        })

    monkeypatch.setattr(carpet_analysis_service, "configured_analyzer", lambda: SimpleNamespace(
        name="customer-vision", version="test-1", analyze=analyze,
    ))
    assert checked(pg_client.get(consent, headers=customer))["decision"] is None
    assert pg_client.put(consent, headers=vendor, json=grant).status_code == 404
    assert pg_client.put(consent, headers=customer, json=grant | {"consent_version": "old"}).status_code == 409
    assert pg_client.post(path, headers=customer).status_code == 403
    assert pg_client.post(path, headers=vendor).status_code == 404
    assert not calls
    ai_grant = checked(pg_client.put(consent, headers=customer, json=grant))
    assert "analiz hizmetine" in ai_grant["consent_text"]
    assert checked(pg_client.put(consent, headers=customer, json=grant)) == ai_grant

    failed = checked(pg_client.post(path, headers=customer), 201)
    assert failed["status"] == "failed"
    assert pg_client.put(f"{path}/{failed['id']}/carpet-profile", headers=customer,
                         json={"has_stains": False}).status_code == 409
    result = checked(pg_client.post(path, headers=customer), 201)
    assert result["carpet_id"] == card["id"] and result["order_item_id"] is None
    assert result["status"] == "succeeded"
    assert result["raw_result"]["texture"]["label"] == "Kısa havlı"
    assert checked(pg_client.post(path, headers=customer)) == result
    assert len(calls) == 2
    image = pg_client.get(f"/api/evidence/photos/{photo['id']}/analysis-image", headers=customer)
    assert image.status_code == 200 and image.headers["cache-control"] == "private, no-store"
    assert checked(pg_client.get(f"/api/carpets/{card['id']}", headers=customer)) == card

    other_base = f"/api/evidence/carpet/{other_card['id']}"
    checked(pg_client.put(other_base + "/photo-consent", headers=customer, json=grant))
    checked(pg_client.put(other_base + "/ai-consent", headers=customer, json=grant))
    other_photo = checked(pg_client.post(other_base + "/photos", headers=customer, files={
        "file": ("other.png", image_bytes(), "image/png"),
    }), 201)
    assert pg_client.put(f"/api/evidence/photos/{other_photo['id']}/analyses/{result['id']}/carpet-profile",
                         headers=customer, json={"has_stains": False}).status_code == 404

    correction = f"{path}/{result['id']}/carpet-profile"
    changes = {"carpet_type_id": checkout["type"], "texture": "Düz dokuma", "has_stains": False,
               "width_m": "2.000", "length_m": "3.000"}
    saved = checked(pg_client.put(correction, headers=customer, json=changes))
    assert (saved["name"], saved["color"], saved["description"]) == ("Yemek odası", "Mavi", "Saçaklı")
    assert saved["texture"] == "Düz dokuma" and saved["has_stains"] is False and saved["sqm"] == 6.0
    assert checked(pg_client.put(correction, headers=customer, json=changes)) == saved
    assert checked(pg_client.put(correction, headers=customer, json={"has_stains": True}))["has_stains"] is True

    with pg_sessions() as session:
        versions = session.scalars(select(CarpetProfileVersion).where(
            CarpetProfileVersion.carpet_id == card["id"],
        ).order_by(CarpetProfileVersion.version_number)).all()
        assert [(row.version_number, row.source_ai_analysis_id, row.has_stains) for row in versions] == [
            (1, result["id"], False), (2, result["id"], True),
        ]
        assert session.scalar(select(func.count()).select_from(OrderItem).where(
            OrderItem.carpet_id == card["id"],
        )) == 0

    checked(pg_client.put(consent, headers=customer, json=grant | {"decision": "withdrawn"}))
    assert checked(pg_client.get(base + "/photo-consent", headers=customer))["decision"] == "granted"
    assert pg_client.post(path, headers=customer).status_code == 403
    assert pg_client.put(correction, headers=customer, json=changes).status_code == 403
    assert pg_client.get(path, headers=vendor).status_code == 404
    assert checked(pg_client.get(path, headers=customer)) == {"items": [result, failed], "has_more": False}
    reloaded = checked(pg_client.get(f"/api/carpets/{card['id']}", headers=customer))
    assert reloaded == saved | {"has_stains": True}
    order = checked(submit(pg_client, checkout, checkout["body"] | {"items": [{"carpet_id": card["id"]}]}), 201)["order"]
    item = order["items"][0]
    assert item["declared_carpet_type_id"] == checkout["type"]
    assert (item["declared_width_m"], item["declared_length_m"], item["declared_has_stains"]) == (2, 3, True)


PREORDER_MEDIA_STEP = next(
    index for index, path in enumerate(schema_files()) if path.name.endswith(CARPET_PROFILE_MEDIA_SQL.name)
)


@pytest.mark.parametrize("pg_sessions", [PREORDER_MEDIA_STEP], indirect=True)
def test_preorder_migration_backfills_accepted_quote_photo_and_analysis(pg_sessions, pg_client, facility, media_store):
    inspections = inspect(pg_client, facility)
    inspection = inspections[0]
    item_id = inspection["order_item_id"]
    assert pg_client.put(
        f"/api/orders/{facility['order']}/ai-consent",
        headers=headers(facility["customer"], "customer"),
        json={"version": POLICY_VERSION, "decision": "granted"},
    ).status_code == 204
    with pg_sessions() as session:
        carpet_id = session.get(OrderItem, item_id).carpet_id
        media = MediaFile(uploaded_by=facility["owner"], storage_bucket="test", storage_key="old-photo",
                          original_name="hali.png", mime_type="image/png", size_bytes=1)
        session.add(media)
        session.flush()
        photo_id = session.scalar(text(
            "INSERT INTO carpet_photos (order_item_id, media_file_id, phase, inspection_id, caption) "
            "VALUES (:item, :media, 'inspection', :inspection, 'Kabul edilen kanıt') RETURNING id"
        ), {"item": item_id, "media": media.id, "inspection": inspection["id"]})
        analysis_id = session.scalar(text(
            "INSERT INTO ai_analyses (order_item_id, photo_id, requested_by, model_name, model_version, status) "
            "VALUES (:item, :photo, :customer, 'old-model', '1', 'succeeded') RETURNING id"
        ), {"item": item_id, "photo": photo_id, "customer": facility["customer"]})
        session.commit()

    quote = offer(pg_client, facility, inspections)
    checked(pg_client.post(
        f"/api/quotes/{quote['id']}/decision",
        headers=headers(facility["customer"], "customer"),
        json={"decision": "accepted", "terms_version": POLICY_VERSION},
    ))

    url = pg_sessions.kw["bind"].url.set(drivername="postgresql")
    with psycopg.connect(url.render_as_string(hide_password=False), autocommit=True) as connection:
        connection.execute(CARPET_PROFILE_MEDIA_SQL.read_text())
    with pg_sessions() as session:
        photo = session.get(CarpetPhoto, photo_id)
        assert (photo.carpet_id, photo.order_item_id, photo.caption) == (carpet_id, item_id, "Kabul edilen kanıt")
        analysis = session.get(CarpetAnalysis, analysis_id)
        assert (analysis.carpet_id, analysis.order_item_id, analysis.model_name) == (carpet_id, item_id, "old-model")
        with pytest.raises(DBAPIError, match="AI analiz kaydı değiştirilemez"), session.begin_nested():
            analysis.model_name = "modified"
            session.flush()
        photo.caption = "Sonradan değişiklik"
        with pytest.raises(DBAPIError, match="kontrol kanıtı değiştirilemez"):
            session.flush()
