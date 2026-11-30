"""Gerçek SQL 18–23 ile dosya, kontrol sürümü ve teklif kanıtı sözleşmesi."""
from datetime import datetime, timezone
from io import BytesIO

import pytest
from PIL import Image
from sqlalchemy import event, func, inspect as inspect_database, select
from sqlalchemy.exc import IntegrityError, OperationalError

from app.main import app
from app.models.evidence import CarpetDamage, CarpetObservationPhoto, CarpetPhoto, MediaFile
from app.models.order import Order
from app.models.role import Role
from app.models.user import User
from app.models.vendor_staff import VendorStaffRole
from app.services.evidence_service import EvidenceService
from app.services.inspection_service import InspectionService
from app.services.order_policy_service import POLICY_VERSION
from app.services.photo_storage import PhotoStorage, get_photo_storage
from app.services.quote_service import QuoteService
from test_appointments_postgresql import pg_booking, pg_client, race  # noqa: F401
from test_facility_quotes_postgresql import checked, draft, facility, inspect, line, send  # noqa: F401
from test_payments_postgresql import apply, begin, bind, decide_quote, provider_result
from test_transport_postgresql import pg_logistics, pg_sessions  # noqa: F401
from test_transport_tasks import headers


def image_bytes(format="PNG", color="red"):
    output = BytesIO()
    Image.new("RGB", (8, 6), color).save(output, format=format)
    return output.getvalue()


@pytest.fixture()
def media_store(pg_client, tmp_path, facility):
    storage = PhotoStorage(tmp_path / "private")
    app.dependency_overrides[get_photo_storage] = lambda: storage
    try:
        response = pg_client.put(
            f"/api/orders/{facility['order']}/photo-consent",
            headers=headers(facility["customer"], "customer"),
            json={"decision": "granted", "version": POLICY_VERSION},
        )
        assert response.status_code == 204, response.text
        yield storage
    finally:
        app.dependency_overrides.pop(get_photo_storage, None)


def set_status(pg_sessions, data, status):
    with pg_sessions() as session:
        session.get(Order, data["order"]).status = status
        session.commit()


def upload(client, data, user=None, *, content=None, mime="image/png", filename="salon.png", **fields):
    body = {"phase": "customer", **fields}
    return client.post(
        f"/api/evidence/order-item/{data['items'][0]}/photos",
        headers=headers(user or data["customer"], "customer"), data=body,
        files={"file": (filename, image_bytes() if content is None else content, mime)},
    )


def inspection_photo(client, data, inspection, *, user=None, **changes):
    return upload(client, data, user or data["owner"], phase="inspection", inspection_id=inspection["id"], **changes)


def offer(client, data, inspections, **changes):
    quote = draft(client, data, **changes)
    for inspection in inspections:
        checked(line(client, data, quote, inspection), 201)
    checked(send(client, data, quote))
    return quote


@pytest.mark.parametrize("format,mime,extension", [("PNG", "image/png", "png"),
                                                 ("JPEG", "image/jpeg", "jpg"),
                                                 ("WEBP", "image/webp", "webp")])
def test_customer_photo_roundtrip_and_retry_preserve_one_file(
    facility, pg_sessions, pg_client, media_store, format, mime, extension,
):
    data, client = facility, pg_client
    set_status(pg_sessions, data, "pending")
    content = image_bytes(format)
    args = dict(content=content, mime=mime, filename=f"../../salon.{extension}", caption="Müşteri beyanı",
                captured_at="2026-11-16T12:00:00+03:00")
    photo = checked(upload(client, data, **args), 201)
    assert (photo["width_px"], photo["height_px"], photo["size_bytes"]) == (8, 6, len(content))
    assert photo["original_name"] == f"salon.{extension}"
    assert len(photo["sha256"]) == 64
    assert "storage_key" not in photo and "storage_bucket" not in photo
    retry = checked(upload(client, data, **args), 201)
    assert retry == photo
    downloaded = client.get(photo["content_url"], headers=headers(data["customer"], "customer"))
    assert downloaded.content == content
    assert downloaded.headers["content-type"] == mime
    assert downloaded.headers["cache-control"] == "private, no-store"
    assert client.get(photo["content_url"]).status_code == 401
    assert client.get(photo["content_url"], headers=headers(data["courier"], "vendor_owner")).status_code == 404
    assert client.get(photo["content_url"], headers=headers(data["owner"], "customer")).status_code == 200
    listing = checked(client.get(f"/api/evidence/order-item/{data['items'][0]}",
                                 headers=headers(data["customer"], "customer")))
    assert listing["photos"] == [photo]
    assert len(list(media_store.root.iterdir())) == 1


def test_upload_auth_and_request_limit_run_before_processing(facility, pg_client, media_store, monkeypatch):
    data = facility
    endpoint = f"/api/evidence/order-item/{data['items'][0]}/photos"
    owner = headers(data["customer"], "customer")
    monkeypatch.setattr("app.routes.evidence.MAX_UPLOAD_BODY_BYTES", 1024)
    envelope = {"content-type": "multipart/form-data; boundary=sample", "content-length": "4096"}
    assert pg_client.post(endpoint, headers=envelope, content=b"").status_code == 401
    assert pg_client.post(endpoint, headers={**owner, **envelope}, content=b"").status_code == 413
    streamed = pg_client.post(
        endpoint, headers={**owner, "content-type": envelope["content-type"]},
        content=iter([b"--sample\r\nContent-Disposition: form-data; name=\"caption\"\r\n\r\n",
                      b"x" * 1024, b"\r\n--sample--\r\n"]),
    )
    assert streamed.status_code == 413, streamed.text
    assert streamed.headers["cache-control"] == "private, no-store"
    assert not media_store.root.exists()


@pytest.mark.parametrize("content,mime,status", [(b"", "image/png", 413),
    (b"not a picture", "image/png", 422), (b"<svg/>", "image/svg+xml", 415),
    (image_bytes(), "image/jpeg", 415), (image_bytes()[:25], "image/png", 422)])
def test_invalid_photos_leave_no_records_or_files(facility, pg_sessions, pg_client, media_store, content, mime, status):
    data = facility
    set_status(pg_sessions, data, "pending")
    assert upload(pg_client, data, content=content, mime=mime).status_code == status
    with pg_sessions() as session:
        assert session.scalar(select(func.count()).select_from(CarpetPhoto).where(
            CarpetPhoto.order_item_id == data["items"][0])) == 0
    assert not media_store.root.exists()


def test_size_pixel_and_form_limits(facility, pg_sessions, pg_client, media_store, monkeypatch):
    data = facility
    set_status(pg_sessions, data, "pending")
    assert upload(pg_client, data, content=b"x" * (10 * 1024 * 1024 + 1)).status_code == 413
    monkeypatch.setattr("app.services.photo_storage.MAX_PHOTO_PIXELS", 20)
    assert upload(pg_client, data).status_code == 422
    assert upload(pg_client, data, phase="inspection").status_code == 422
    assert upload(pg_client, data, inspection_id=1, captured_at="2026-11-16T12:00:00Z").status_code == 422
    assert upload(pg_client, data, captured_at="2026-11-16T12:00:00").status_code == 422
    assert not media_store.root.exists()


def test_stain_damage_and_photo_links_match_the_same_control(facility, pg_client, media_store):
    data, client = facility, pg_client
    inspections = inspect(client, data)
    inspection = inspections[0]
    photo = checked(inspection_photo(client, data, inspection), 201)
    owner = headers(data["owner"], "vendor_owner")
    base = f"/api/evidence/order-item/{data['items'][0]}"
    stain = checked(client.post(base + "/stains", headers=owner, json={
        "inspection_id": inspection["id"], "stain_type_id": 2, "quantity": 2, "severity": "medium",
    }), 201)
    damage = checked(client.post(base + "/damages", headers=owner, json={
        "inspection_id": inspection["id"], "damage_type": "fringe_problem", "description": "Saçak aşınması",
    }), 201)
    path = f"/api/evidence/photos/{photo['id']}/links"
    for fields in [{"stain_id": stain["id"]}, {"damage_id": damage["id"]}]:
        saved = checked(client.post(path, headers=owner, json=fields), 201)
        assert checked(client.post(path, headers=owner, json=fields), 201) == saved
    assert client.post(path, headers=owner, json={}).status_code == 422
    assert client.post(path, headers=owner, json={"stain_id": stain["id"], "damage_id": damage["id"]}).status_code == 422
    assert client.post(path, headers=owner, json={"damage_id": 9999999}).status_code == 404
    foreign = checked(client.post(f"/api/evidence/order-item/{data['items'][1]}/damages", headers=owner, json={
        "inspection_id": inspections[1]["id"], "damage_type": "tear", "description": "Yırtık",
    }), 201)
    assert client.post(path, headers=owner, json={"damage_id": foreign["id"]}).status_code == 404
    assert inspection_photo(client, data, inspections[1]).status_code == 409
    listing = checked(client.get(base, headers=headers(data["customer"], "customer")))
    assert len(listing["photos"]) == 1 and len(listing["stains"]) == 1
    assert listing["stains"][0]["stain_type_name"] == "Kahve"
    assert len(listing["damages"]) == 1 and len(listing["links"]) == 2
    assert client.post(path, headers=headers(data["courier"], "vendor_owner"),
                       json={"damage_id": damage["id"]}).status_code == 404
    quote = offer(client, data, inspections)
    archived = checked(client.get(f"/api/evidence/quote/{quote['id']}", headers=owner))["items"][0]
    assert archived["inspection_id"] == inspection["id"]
    assert archived["stains"] == listing["stains"] and archived["links"] == listing["links"]


def test_customer_report_locks_apply_to_legacy_stain_endpoint(facility, pg_sessions, pg_client, media_store):
    data, client = facility, pg_client
    set_status(pg_sessions, data, "pending")
    photo = checked(upload(client, data), 201)
    customer = headers(data["customer"], "customer")
    base = f"/api/evidence/order-item/{data['items'][0]}"
    stain = checked(client.post(base + "/stains", headers=customer, json={"stain_type_id": 1}), 201)
    damage = checked(client.post(base + "/damages", headers=customer,
                                json={"damage_type": "tear", "description": "Küçük yırtık"}), 201)
    path = f"/api/evidence/photos/{photo['id']}/links"
    checked(client.post(path, headers=customer, json={"stain_id": stain["id"]}), 201)
    set_status(pg_sessions, data, "picked_up")
    assert upload(client, data, caption="Alımdan sonra").status_code == 409
    assert client.post(base + "/damages", headers=customer,
                       json={"damage_type": "tear", "description": "Sonradan"}).status_code == 409
    assert client.post(f"/api/stains/order-item/{data['items'][0]}", headers=customer,
                       json={"stain_type_id": 1}).status_code == 409
    assert client.post(path, headers=customer, json={"damage_id": damage["id"]}).status_code == 409
    assert checked(upload(client, data), 201)["id"] == photo["id"]


def test_sent_quote_evidence_stays_on_its_control_after_revision(facility, pg_client, media_store):
    data, client = facility, pg_client
    inspections = inspect(client, data)
    owner = headers(data["owner"], "vendor_owner")
    customer = headers(data["customer"], "customer")
    original_photo = checked(inspection_photo(client, data, inspections[0]), 201)
    quote = offer(client, data, inspections)
    path = f"/api/evidence/quote/{quote['id']}"
    original = checked(client.get(path, headers=customer))
    assert original["items"][0]["photos"][0]["id"] == original_photo["id"]
    assert inspection_photo(client, data, inspections[0], caption="Sonradan kanıt").status_code == 409
    checked(client.post(f"/api/quotes/{quote['id']}/decision", headers=customer, json={"decision": "rejected"}))
    revised_control = checked(client.post(f"/api/inspections/order-item/{data['items'][0]}", headers=owner, json={
        "carpet_type_id": data["type"], "length_m": 2, "width_m": 3, "has_stains": False,
    }), 201)
    assert revised_control["version_number"] == 2
    assert inspection_photo(client, data, inspections[0], caption="Eski sürüme ekleme").status_code == 409
    new_photo = checked(inspection_photo(client, data, revised_control, content=image_bytes(color="blue")), 201)
    revised_quote = offer(client, data, [revised_control, inspections[1]],
                          previous_quote_id=quote["id"], revision_reason="Kontrol ve kanıt düzeltildi")
    latest = checked(client.get(f"/api/evidence/quote/{revised_quote['id']}", headers=customer))
    assert latest["items"][0]["photos"][0]["id"] == new_photo["id"]
    assert checked(client.get(path, headers=customer)) == original
    checked(client.post(f"/api/quotes/{revised_quote['id']}/decision", headers=customer, json={"decision": "accepted"}))
    assert client.post(f"/api/inspections/order-item/{data['items'][0]}", headers=owner, json={
        "carpet_type_id": data["type"], "length_m": 2, "width_m": 3, "has_stains": False,
    }).status_code == 409
    assert client.delete(original_photo["content_url"], headers=owner).status_code == 405


def test_frozen_control_rejects_new_observations_even_after_state_reset(facility, pg_sessions, pg_client, media_store):
    data, client = facility, pg_client
    inspections = inspect(client, data)
    photo = checked(inspection_photo(client, data, inspections[0]), 201)
    owner = headers(data["owner"], "vendor_owner")
    base = f"/api/evidence/order-item/{data['items'][0]}"
    damage = checked(client.post(base + "/damages", headers=owner, json={
        "inspection_id": inspections[0]["id"], "damage_type": "tear", "description": "Yırtık",
    }), 201)
    offer(client, data, inspections)
    set_status(pg_sessions, data, "under_inspection")
    assert inspection_photo(client, data, inspections[0], caption="Sonradan").status_code == 409
    assert client.post(base + "/stains", headers=owner, json={
        "inspection_id": inspections[0]["id"], "stain_type_id": 1,
    }).status_code == 409
    assert client.post(f"/api/evidence/photos/{photo['id']}/links", headers=owner,
                       json={"damage_id": damage["id"]}).status_code == 409


def test_active_quality_role_and_inspection_author_are_checked(facility, pg_sessions, pg_client, media_store):
    data, client = facility, pg_client
    inspection = inspect(client, data)[0]
    assert inspection_photo(client, data, inspection, user=data["courier"]).status_code == 404
    with pg_sessions() as session:
        role = VendorStaffRole(staff_id=data["staff"], role_code="quality_control", assigned_by=data["owner"])
        session.add(role)
        session.commit()
        role_id = role.id
    photo = checked(upload(client, data, data["courier"], phase="inspection", inspection_id=inspection["id"]), 201)
    assert client.post(f"/api/evidence/order-item/{data['items'][0]}/stains",
                       headers=headers(data["courier"], "vendor_owner"), json={
                           "inspection_id": inspection["id"], "stain_type_id": 1,
                       }).status_code == 403
    with pg_sessions() as session:
        role = session.get(VendorStaffRole, role_id)
        role.revoked_at = datetime.now(timezone.utc)
        role.revoked_by = data["owner"]
        session.commit()
    assert client.get(photo["content_url"], headers=headers(data["courier"], "quality_control")).status_code == 404


def test_storage_and_database_failure_cleanup(facility, pg_sessions, pg_client, media_store, monkeypatch):
    data = facility
    set_status(pg_sessions, data, "pending")
    with monkeypatch.context() as patch:
        patch.setattr("app.services.private_file_storage.os.fsync", lambda _: (_ for _ in ()).throw(OSError("disk")))
        assert upload(pg_client, data).status_code == 503
    assert list(media_store.root.iterdir()) == []
    engine = pg_sessions.kw["bind"]

    def fail_photo_insert(connection, cursor, statement, parameters, context, executemany):
        if statement.startswith("INSERT INTO carpet_photos"):
            raise IntegrityError("test rollback", {}, Exception("insert failed"))

    event.listen(engine, "before_cursor_execute", fail_photo_insert)
    try:
        assert upload(pg_client, data).status_code == 409
    finally:
        event.remove(engine, "before_cursor_execute", fail_photo_insert)
    assert list(media_store.root.iterdir()) == []
    with pg_sessions() as session:
        assert session.scalar(select(func.count()).select_from(MediaFile).where(MediaFile.uploaded_by == data["customer"])) == 0


def test_lost_commit_acknowledgement_can_be_retried(facility, pg_sessions, pg_client, media_store, monkeypatch):
    data = facility
    set_status(pg_sessions, data, "pending")
    session_class = pg_sessions.class_
    original_commit = session_class.commit

    def commit_then_lose_response(session):
        original_commit(session)
        raise OperationalError("lost commit response", {}, Exception("connection lost"), connection_invalidated=True)

    with monkeypatch.context() as patch:
        patch.setattr(session_class, "commit", commit_then_lose_response)
        assert upload(pg_client, data).status_code == 503
    photo = checked(upload(pg_client, data), 201)
    assert pg_client.get(photo["content_url"], headers=headers(data["customer"], "customer")).content == image_bytes()
    assert len(list(media_store.root.iterdir())) == 1


def test_parallel_upload_retries_store_one_photo(facility, pg_sessions, pg_client, media_store):
    data = facility
    set_status(pg_sessions, data, "pending")

    def operation(session):
        EvidenceService.upload_photo(session, data["customer"], data["items"][0], {
            "phase": "customer", "inspection_id": None, "caption": None, "captured_at": None,
        }, image_bytes(), "image/png", "salon.png", media_store)

    assert race(pg_sessions, [operation, operation]) == ["ok", "ok"]
    assert len(list(media_store.root.iterdir())) == 1
    with pg_sessions() as session:
        assert session.scalar(select(func.count()).select_from(CarpetPhoto).where(
            CarpetPhoto.order_item_id == data["items"][0])) == 1


def test_upload_and_quote_send_share_order_lock(facility, pg_sessions, pg_client, media_store):
    data, client = facility, pg_client
    inspections = inspect(client, data)
    quote = draft(client, data)
    for inspection in inspections:
        checked(line(client, data, quote, inspection), 201)
    result = race(pg_sessions, [
        lambda session: QuoteService.send_quote(session, data["owner"], quote["id"], None),
        lambda session: EvidenceService.upload_photo(session, data["owner"], data["items"][0], {
            "phase": "inspection", "inspection_id": inspections[0]["id"], "caption": None, "captured_at": None,
        }, image_bytes(), "image/png", "salon.png", media_store),
    ])
    assert result in [["ok", "ok"], ["conflict", "ok"]]
    bundle = checked(client.get(f"/api/evidence/quote/{quote['id']}", headers=headers(data["customer"], "customer")))
    assert len(bundle["items"][0]["photos"]) == (1 if result == ["ok", "ok"] else 0)


def test_corrupt_file_and_unsafe_storage_key_are_not_served(facility, pg_sessions, pg_client, media_store):
    data, client = facility, pg_client
    set_status(pg_sessions, data, "pending")
    photo = checked(upload(client, data), 201)
    customer = headers(data["customer"], "customer")
    file_path = next(media_store.root.iterdir())
    file_path.write_bytes(b"tampered")
    assert client.get(photo["content_url"], headers=customer).status_code == 503
    with pg_sessions() as session:
        session.get(MediaFile, photo["media_file_id"]).storage_key = "../../.env"
        session.commit()
    assert client.get(photo["content_url"], headers=customer).status_code == 503


def test_foreign_customer_and_inactive_user_cannot_read_evidence(facility, pg_sessions, pg_client, media_store):
    data, client = facility, pg_client
    set_status(pg_sessions, data, "pending")
    photo = checked(upload(client, data), 201)
    with pg_sessions() as session:
        customer = User(full_name="Diğer Müşteri", phone_number=f"foreign-{data['customer']}", password_hash="unused")
        customer.roles.append(session.scalar(select(Role).where(Role.code == "customer")))
        session.add(customer)
        session.commit()
        foreign_id = customer.id
    foreign = headers(foreign_id, "customer")
    assert client.get(photo["content_url"], headers=foreign).status_code == 404
    assert upload(client, data, foreign_id).status_code == 404
    with pg_sessions() as session:
        session.get(User, data["customer"]).is_active = False
        session.commit()
    assert client.get(photo["content_url"], headers=headers(data["customer"], "customer")).status_code == 403


def test_operation_photo_stages_and_optional_legacy_checksum(facility, pg_sessions, pg_client, media_store):
    data, client = facility, pg_client
    assert upload(client, data, data["owner"], phase="before").status_code == 409
    assert upload(client, data, data["owner"], phase="after").status_code == 409
    decide_quote(client, data)
    apply(pg_sessions, provider_result(bind(pg_sessions, begin(pg_sessions, data))))
    before = checked(upload(client, data, data["owner"], phase="before"), 201)
    set_status(pg_sessions, data, "washed")
    after = checked(upload(client, data, data["owner"], phase="after"), 201)
    assert before["id"] != after["id"]
    with pg_sessions() as session:
        session.get(MediaFile, before["media_file_id"]).sha256 = None
        session.commit()
    assert client.get(before["content_url"], headers=headers(data["owner"], "vendor_owner")).content == image_bytes()


def test_withdrawn_photo_consent_blocks_new_uploads_without_losing_existing_evidence(
    facility, pg_sessions, pg_client, media_store,
):
    data, client = facility, pg_client
    set_status(pg_sessions, data, "pending")
    path = f"/api/orders/{data['order']}"
    customer = headers(data["customer"], "customer")
    photo = checked(upload(client, data), 201)
    withdrawal = {"decision": "withdrawn", "version": POLICY_VERSION}
    assert client.put(path + "/photo-consent", headers=headers(data["owner"], "customer"), json=withdrawal).status_code == 404
    for _ in range(2):
        assert client.put(path + "/photo-consent", headers=customer, json=withdrawal).status_code == 204
    assert checked(client.get(path + "/policies", headers=customer))["photo_storage"]["decision"] == "withdrawn"
    assert client.put(path + "/photo-consent", headers=customer, json=withdrawal | {"version": "old"}).status_code == 409
    assert upload(client, data, filename="new.png").status_code == 409
    assert client.get(photo["content_url"], headers=customer).content == image_bytes()


def test_catalog_and_versioned_observation_corrections(facility, pg_client, media_store):
    data, client = facility, pg_client
    inspection = inspect(client, data)[0]
    owner = headers(data["owner"], "vendor_owner")
    types = checked(client.get("/api/evidence/stain-types", headers=owner))
    other = next(row for row in types if row["code"] == "other")
    assert other["requires_description"] is True
    base = f"/api/evidence/order-item/{data['items'][0]}"
    assert client.post(base + "/stains", headers=owner, json={
        "inspection_id": inspection["id"], "stain_type_id": other["id"],
    }).status_code == 409
    original = checked(client.post(base + "/stains", headers=owner, json={
        "inspection_id": inspection["id"], "stain_type_id": other["id"], "custom_type_name": "Çikolata",
    }), 201)
    corrected = checked(client.post(base + "/stains", headers=owner, json={
        "inspection_id": inspection["id"], "stain_type_id": other["id"], "custom_type_name": "Çikolata",
        "supersedes_id": original["id"], "quantity": 2,
    }), 201)
    listing = checked(client.get(base, headers=owner))
    assert [row["id"] for row in listing["stains"]] == [original["id"], corrected["id"]]
    assert listing["stains"][0]["quantity"] == 1


def test_reinspection_and_customer_decision_cannot_both_succeed(facility, pg_sessions, pg_client, media_store):
    data, client = facility, pg_client
    inspections = inspect(client, data)
    quote = offer(client, data, inspections)
    result = race(pg_sessions, [
        lambda session: InspectionService.create_inspection(session, data["items"][0], data["owner"], {
            "carpet_type_id": data["type"], "length_m": 2, "width_m": 3, "has_stains": False,
        }),
        lambda session: QuoteService.decide(session, data["customer"], quote["id"], {"decision": "accepted"}),
    ])
    assert result == ["conflict", "ok"]
    with pg_sessions() as session:
        assert session.get(Order, data["order"]).status in {"under_inspection", "awaiting_payment"}


@pytest.mark.parametrize("model", [MediaFile, CarpetPhoto, CarpetDamage, CarpetObservationPhoto])
def test_evidence_models_match_existing_sql_columns(pg_sessions, model):
    engine = pg_sessions.kw["bind"]
    sql_columns = inspect_database(engine).get_columns(model.__tablename__)
    assert {row["name"] for row in sql_columns} == set(model.__table__.columns.keys())
    for row in sql_columns:
        column = model.__table__.columns[row["name"]]
        assert row["type"].compile(dialect=engine.dialect) == column.type.compile(dialect=engine.dialect), row["name"]
        assert row["nullable"] == column.nullable, row["name"]
