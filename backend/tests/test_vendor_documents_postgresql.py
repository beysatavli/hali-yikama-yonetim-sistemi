from uuid import uuid4

import pytest
from sqlalchemy import func, select

from app.main import app
from app.models.evidence import MediaFile
from app.models.user import User
from app.models.vendor import Vendor
from app.models.vendor_document import VendorDocument
from app.models.vendor_staff import VendorStaffRole
from app.services.vendor_document_storage import VendorDocumentStorage, get_vendor_document_storage
from test_admin_orders_postgresql import admin  # noqa: F401
from test_appointments_postgresql import pg_client  # noqa: F401
from test_evidence_postgresql import image_bytes
from test_payments_postgresql import in_parallel
from test_transport_postgresql import pg_logistics, pg_sessions  # noqa: F401
from test_transport_tasks import headers


ADMIN = "/api/admin/vendor-documents"


@pytest.fixture()
def documents_store(tmp_path):
    storage = VendorDocumentStorage(tmp_path / "vendor_documents")
    app.dependency_overrides[get_vendor_document_storage] = lambda: storage
    try:
        yield storage
    finally:
        app.dependency_overrides.pop(get_vendor_document_storage, None)


@pytest.fixture()
def draft_vendor(pg_sessions):
    with pg_sessions() as session:
        owner = User(full_name="Başvuru Sahibi", phone_number=uuid4().hex[:20], password_hash="unused")
        session.add(owner)
        session.flush()
        vendor = Vendor(owner_user_id=owner.id, company_name="Başvuru Firması", phone_number="5550000000")
        session.add(vendor)
        session.flush()
        ids = (vendor.id, owner.id)
        session.commit()
    return ids


def document_path(vendor_id):
    return f"/api/vendors/{vendor_id}/documents"


def submit(client, vendor, token, *, content=None, name="vergi.pdf", mime="application/pdf", **fields):
    return client.post(
        document_path(vendor), headers=token, data={"document_type": "tax_certificate", **fields},
        files={"file": (name, image_bytes("PDF") if content is None else content, mime)},
    )


def test_draft_owner_can_upload_download_and_follow_review_history(
    pg_client, pg_sessions, draft_vendor, admin, documents_store,
):
    vendor_id, owner = draft_vendor
    owner_token = headers(owner, "vendor_owner")
    admin_id, admin_token = admin
    payload = image_bytes("PDF")
    args = {"content": payload, "name": "../../Vergi Levhası.pdf", "valid_from": "2026-11-01", "valid_until": "2027-11-01"}

    uploaded = submit(pg_client, vendor_id, owner_token, **args)
    assert uploaded.status_code == 201, uploaded.text
    first = uploaded.json()
    document_id = first["id"]
    assert uploaded.headers["cache-control"] == "private, no-store"
    assert first["original_file_name"] == "Vergi Levhası.pdf"
    assert first["status"] == "pending" and first["version_number"] == 1
    assert first["valid_until"] == args["valid_until"]
    assert first["reviewed_at"] is None and first["submitted_at"]
    assert not {"file_reference", "storage_key", "storage_bucket"} & first.keys()

    retry = submit(pg_client, vendor_id, owner_token, **args)
    assert retry.status_code == 200 and retry.json() == first
    assert len(list(documents_store.root.iterdir())) == 1
    for path, token in [
        (f"{document_path(vendor_id)}/{document_id}/content", owner_token),
        (f"{ADMIN}/{document_id}/content", admin_token),
    ]:
        downloaded = pg_client.get(path, headers=token)
        assert downloaded.status_code == 200 and downloaded.content == payload
        assert downloaded.headers["content-type"] == "application/pdf"
        assert downloaded.headers["cache-control"] == "private, no-store"
        assert downloaded.headers["x-content-type-options"] == "nosniff"
        assert downloaded.headers["content-disposition"] == "attachment; filename*=UTF-8''Vergi%20Levhas%C4%B1.pdf"

    review = f"{ADMIN}/{document_id}/review"
    assert pg_client.patch(review, headers=admin_token, json={"status": "rejected", "review_note": " "}).status_code == 422
    reason = {"status": "rejected", "review_note": "  Belgenin tarihi okunmuyor.  "}
    response = pg_client.patch(review, headers=admin_token, json=reason)
    assert response.status_code == 200, response.text
    rejected = response.json()
    assert rejected["reviewed_by"] == admin_id and rejected["reviewed_at"]
    assert rejected["review_note"] == reason["review_note"].strip()
    assert pg_client.patch(review, headers=admin_token, json=reason).json() == rejected
    assert pg_client.patch(review, headers=admin_token, json={"status": "approved"}).status_code == 409

    replacement = submit(pg_client, vendor_id, owner_token, **args)
    assert replacement.status_code == 201, replacement.text
    second = replacement.json()
    assert second["version_number"] == 2 and second["status"] == "pending"
    assert second["id"] != first["id"]
    page = pg_client.get(document_path(vendor_id), headers=owner_token, params={"limit": 1})
    assert page.json() == {"items": [second], "has_more": True}
    next_page = pg_client.get(document_path(vendor_id), headers=owner_token, params={"limit": 1, "offset": 1})
    assert next_page.json() == {"items": [rejected], "has_more": False}
    queue = pg_client.get(ADMIN, headers=admin_token, params={"vendor_id": vendor_id, "status": "pending"})
    assert queue.json() == {"items": [second], "has_more": False}
    approved = pg_client.patch(f"{ADMIN}/{second['id']}/review", headers=admin_token, json={"status": "approved"})
    assert approved.status_code == 200 and approved.json()["status"] == "approved"
    with pg_sessions() as session:
        assert session.get(Vendor, vendor_id).status == "draft"
        stored = session.get(VendorDocument, document_id)
        media = session.get(MediaFile, int(stored.file_reference.removeprefix("media:")))
        assert stored.status == "rejected" and media.storage_bucket == documents_store.bucket
        assert documents_store.read(media) == payload


def test_company_and_live_admin_permissions(pg_client, pg_sessions, draft_vendor, pg_logistics, admin, documents_store):
    draft, draft_owner = draft_vendor
    vendor = pg_logistics["vendor"]
    owner = headers(pg_logistics["owner"], "vendor_owner")
    staff_id, staff_user = pg_logistics["staff"], pg_logistics["courier"]
    manager = headers(staff_user, "vendor_manager")
    other = headers(draft_owner, "vendor_owner")
    response = submit(pg_client, vendor, owner, content=image_bytes(), name="ruhsat.png", mime="image/png")
    assert response.status_code == 201, response.text
    document_id = response.json()["id"]
    company_file = f"{document_path(vendor)}/{document_id}/content"
    admin_file = f"{ADMIN}/{document_id}/content"
    assert pg_client.get(company_file).status_code == 401
    assert pg_client.get(company_file, headers=manager).status_code == 404
    assert pg_client.get(company_file, headers=other).status_code == 404
    assert pg_client.get(f"{document_path(draft)}/{document_id}/content", headers=other).status_code == 404
    assert submit(pg_client, vendor, other).status_code == 404
    assert pg_client.get(ADMIN, headers=owner).status_code == 403
    assert pg_client.get(admin_file, headers=headers(draft_owner, "admin")).status_code == 403
    admin_id, admin_token = admin
    assert pg_client.get(admin_file, headers=admin_token).status_code == 200
    with pg_sessions() as session:
        session.add(VendorStaffRole(staff_id=staff_id, role_code="vendor_manager", assigned_by=pg_logistics["owner"]))
        admin_user = session.get(User, admin_id)
        admin_user.roles.clear()
        session.commit()
    assert pg_client.get(company_file, headers=manager).status_code == 200
    assert pg_client.get(admin_file, headers=admin_token).status_code == 403
    assert pg_client.patch(f"{ADMIN}/{document_id}/review", headers=admin_token, json={"status": "approved"}).status_code == 403
    with pg_sessions() as session:
        session.get(User, staff_user).is_active = False
        session.commit()
    assert pg_client.get(company_file, headers=manager).status_code == 403


def test_invalid_uploads_do_not_write_and_limits_apply_to_streams(
    pg_client, pg_sessions, draft_vendor, documents_store, monkeypatch,
):
    vendor, owner = draft_vendor
    token = headers(owner, "vendor_owner")
    path = document_path(vendor)
    for fields, expected in [
        ({"content": b"not a pdf"}, 415),
        ({"content": b"%PDF-1.7\ntruncated"}, 422),
        ({"content": b""}, 413),
        ({"mime": "text/plain"}, 415),
        ({"document_type": "invalid"}, 422),
        ({"valid_from": "2027-01-01", "valid_until": "2026-01-01"}, 422),
    ]:
        response = submit(pg_client, vendor, token, **fields)
        assert response.status_code == expected, response.text
        assert response.headers["cache-control"] == "private, no-store"
    monkeypatch.setattr("app.routes.vendor_documents.MAX_UPLOAD_BODY_BYTES", 1024)
    envelope = {"content-type": "multipart/form-data; boundary=test", "content-length": "4096"}
    assert pg_client.post(path, headers=envelope, content=b"").status_code == 401
    assert pg_client.post(path, headers={**headers(owner, "customer"), **envelope}, content=b"").status_code == 403
    assert pg_client.post(path, headers={**token, **envelope}, content=b"").status_code == 413
    streamed = pg_client.post(
        path, headers={**token, "content-type": envelope["content-type"]},
        content=iter([b"--test\r\nContent-Disposition: form-data; name=\"file\"; filename=\"test.pdf\"\r\n",
                      b"\r\n", b"x" * 1024, b"\r\n--test--\r\n"]),
    )
    assert streamed.status_code == 413, streamed.text
    assert not documents_store.root.exists()
    with pg_sessions() as session:
        assert session.scalar(select(func.count()).select_from(VendorDocument).where(VendorDocument.vendor_id == vendor)) == 0


def test_concurrent_retry_keeps_one_version_and_corruption_creates_replacement(
    pg_client, pg_sessions, draft_vendor, documents_store,
):
    vendor, owner = draft_vendor
    token = headers(owner, "vendor_owner")
    content = image_bytes("JPEG")
    args = {"content": content, "name": "sicil.jpg", "mime": "image/jpeg", "document_type": "trade_registry"}
    first, second = in_parallel(lambda: submit(pg_client, vendor, token, **args))
    assert sorted([first.status_code, second.status_code]) == [200, 201]
    assert first.json() == second.json()
    assert len(list(documents_store.root.iterdir())) == 1
    document_id = first.json()["id"]
    file_path = f"{document_path(vendor)}/{document_id}/content"
    assert pg_client.get(file_path, headers=token).content == content
    with pg_sessions() as session:
        document = session.get(VendorDocument, document_id)
        media = session.get(MediaFile, int(document.file_reference.removeprefix("media:")))
        documents_store.path(media.storage_key).write_bytes(b"!" * len(content))
    assert pg_client.get(file_path, headers=token).status_code == 503
    replacement = submit(pg_client, vendor, token, **args)
    assert replacement.status_code == 201, replacement.text
    assert replacement.json()["version_number"] == 2
