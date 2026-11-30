"""Gerçek (SQLite bellek içi) veritabanı ile uçtan uca güvenlik/yetki testleri.

Diğer testlerin aksine burada servis/repository'ler mock'lanmaz: kayıt, giriş,
firma profili, fiyat, halı, leke akışları gerçek bir veritabanı üzerinden
çalışır. Gerçek PostgreSQL'e dokunulmaz.
"""

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import BigInteger, create_engine, text
from sqlalchemy.ext.compiler import compiles
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool
from sqlalchemy.schema import DefaultClause

from app.database import Base, get_db
from app.auth.jwt import create_access_token
from app.main import app

# Tabloların Base.metadata'ya kaydolması için tüm modeller içe aktarılır.
from app.models import (  # noqa: F401
    carpet,
    extra_service,
    order,
    stain,
    user,
    vendor,
    vendor_service,
)
from app.models.carpet_type import CarpetType
from app.models.extra_service import ExtraService
from app.models.role import Role
from app.models.stain_type import StainType
from app.models.user import User
from app.models.vendor import Vendor
from app.scripts.create_admin import create_or_promote_admin


@compiles(BigInteger, "sqlite")
def compile_bigint_as_integer_for_sqlite(type_, compiler, **kwargs):
    # SQLite only auto-generates primary keys declared with INTEGER affinity.
    return "INTEGER"


@pytest.fixture()
def env(monkeypatch):
    engine = create_engine(
        "sqlite://",
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
    )
    # The production SQL uses a PostgreSQL UUID cast in this default. These
    # integration tests use SQLite, so replace only the DDL default while the
    # test schema is created; application behavior and PostgreSQL schema remain
    # unchanged.
    order_number = Base.metadata.tables["orders"].c.order_number
    postgres_default = order_number.server_default
    order_number.server_default = DefaultClause(text("'SIP-SQLITE-TEST'"))
    tracking_code = Base.metadata.tables["order_items"].c.tracking_code
    postgres_tracking_default = tracking_code.server_default
    tracking_code.server_default = DefaultClause(
        text("'00000000-0000-4000-8000-000000000001'")
    )
    try:
        Base.metadata.create_all(engine)
    finally:
        order_number.server_default = postgres_default
        tracking_code.server_default = postgres_tracking_default
    TestingSession = sessionmaker(bind=engine, autoflush=False)

    # The production SQL seeds these role and catalog rows. Add a minimal test
    # fixture with stable IDs so the API tests exercise the current SQL contract.
    with TestingSession() as session:
        roles = [
            Role(id=1, code="customer", name="Müşteri"),
            Role(id=2, code="vendor_owner", name="Firma Sahibi"),
            Role(id=3, code="vendor_manager", name="Firma Yöneticisi"),
            Role(id=4, code="operations_staff", name="Operasyon Personeli"),
            Role(id=5, code="courier", name="Kurye"),
            Role(id=6, code="quality_control", name="Kalite Kontrol"),
            Role(id=7, code="admin", name="Platform Yöneticisi"),
            Role(id=8, code="super_admin", name="Üst Yönetici"),
        ]
        session.add_all(roles)
        session.flush()
        admin_role = next(role for role in roles if role.code == "admin")
        session.add(
            User(
                id=99999,
                full_name="Test Admin",
                phone_number="5559999999",
                password_hash="not-used-by-tests",
                roles=[admin_role],
            )
        )
        session.add_all(
            [
                CarpetType(id=1, code="test_standard", name="Test Standart"),
                StainType(id=1, code="coffee", name="Kahve"),
                ExtraService(id=1, code="test_extra", name="Test Ek Hizmet"),
            ]
        )
        session.commit()

    def override_get_db():
        session = TestingSession()
        try:
            yield session
        finally:
            session.close()

    app.dependency_overrides[get_db] = override_get_db

    # `with Session(engine)` kullanan eski route'ları da test veritabanına yönlendir.
    for module in ("users", "auth", "vendor", "vendor_services"):
        monkeypatch.setattr(f"app.routes.{module}.engine", engine)

    client = TestClient(app)
    yield client, TestingSession

    app.dependency_overrides.pop(get_db, None)
    engine.dispose()


PASSWORD = "test1234"


def test_vendor_admin_review_rechecks_current_role(env):
    client, sessions = env
    register(client, "5554000001", "/api/users/vendor")
    owner = login_headers(client, "5554000001")
    profile = client.post("/api/vendors/", headers=owner, json={
        "company_name": "Bekleyen Firma", "phone_number": "5554000001",
    })
    assert profile.status_code == 201
    vendor_id = profile.json()["id"]
    assert client.post("/api/vendors/me/submit", headers=owner).status_code == 200

    admin = {"Authorization": "Bearer " + create_access_token({
        "user_id": 99999, "roles": ["admin"],
    })}
    review_url = f"/api/vendors/{vendor_id}/review"
    assert client.get("/api/vendors/admin", headers=owner).status_code == 403
    listed = client.get("/api/vendors/admin", headers=admin)
    assert listed.status_code == 200
    assert [(row["id"], row["status"]) for row in listed.json()] == [(vendor_id, "pending")]

    with sessions() as session:
        session.get(User, 99999).is_active = False
        session.commit()
    assert client.get("/api/vendors/admin", headers=admin).status_code == 403
    assert client.patch(review_url, headers=admin, json={"status": "approved"}).status_code == 403
    with sessions() as session:
        session.get(User, 99999).is_active = True
        session.commit()
    assert client.patch(review_url, headers=admin, json={"status": "approved"}).status_code == 200
    assert client.patch(review_url, headers=admin, json={"status": "rejected"}).status_code == 409
    with sessions() as session:
        vendor = session.get(Vendor, vendor_id)
        assert (vendor.status, vendor.reviewed_by) == ("approved", 99999)


def test_vendor_profile_write_only_changes_the_selected_firm(env):
    client, sessions = env
    owner, vendor_id = make_vendor(client, "5554000003")
    other_owner, other_id = make_vendor(client, "5554000004")
    path = f"/api/vendors/{vendor_id}/profile"
    assert client.patch(path, headers=other_owner, json={"company_name": "Başka"}).status_code == 403
    assert client.patch(path, headers=owner, json={"company_name": None}).status_code == 422
    result = client.patch(path, headers=owner, json={"company_name": "  Moda Halı  ", "email": None})
    assert result.status_code == 200, result.text
    with sessions() as session:
        assert session.get(Vendor, vendor_id).company_name == "Moda Halı"
        assert session.get(Vendor, vendor_id).phone_number == "5554000003"
        assert session.get(Vendor, other_id).company_name == "Test Halı Yıkama"


def register(client, phone, path="/api/users/"):
    response = client.post(
        path,
        json={
            "full_name": "Test Kullanıcı",
            "phone_number": phone,
            "password": PASSWORD,
        },
    )
    assert response.status_code == 200, response.text
    return response.json()


def login_headers(client, phone):
    response = client.post(
        "/api/auth/login",
        json={"phone_number": phone, "password": PASSWORD},
    )
    assert response.status_code == 200, response.text
    return {"Authorization": f"Bearer {response.json()['access_token']}"}


def make_customer(client, phone):
    register(client, phone)
    return login_headers(client, phone)


def make_vendor(client, phone, company="Test Halı Yıkama"):
    register(client, phone, "/api/users/vendor")
    headers = login_headers(client, phone)
    response = client.post(
        "/api/vendors/",
        headers=headers,
        json={
            "company_name": company,
            "phone_number": phone,
        },
    )
    assert response.status_code == 201, response.text
    vendor_id = response.json()["id"]
    submitted = client.post("/api/vendors/me/submit", headers=headers)
    assert submitted.status_code == 200, submitted.text
    admin_token = create_access_token({"user_id": 99999, "roles": ["admin"]})
    approved = client.patch(
        f"/api/vendors/{vendor_id}/review",
        headers={"Authorization": f"Bearer {admin_token}"},
        json={"status": "approved", "review_note": "Test onayı"},
    )
    assert approved.status_code == 200, approved.text
    return headers, vendor_id


def make_carpet(client, headers):
    response = client.post(
        "/api/carpets/",
        headers=headers,
        json={"name": "Test Halısı", "carpet_type_id": 1, "length_m": 2, "width_m": 3},
    )
    assert response.status_code == 201, response.text
    return response.json()["id"]


def make_order_item(client, headers, carpet_id):
    _, vendor_id = make_vendor(client, "5550000088", "Test Sipariş Firması")
    address = {
        "recipient_name": "Test Müşteri",
        "recipient_phone": "5550000089",
        "city_name": "İstanbul",
        "district_name": "Kadıköy",
        "neighborhood": "Moda",
        "address_line": "Test Sokak No: 1",
    }
    response = client.post(
        "/api/orders/",
        headers=headers,
        json={
            "vendor_id": vendor_id,
            "pickup_address": address,
            "delivery_address": address,
            "items": [{"carpet_id": carpet_id}],
        },
    )
    assert response.status_code == 201, response.text
    return response.json()["items"][0]["id"]


# ---------------------------------------------------------------- CORS


def test_cors_allows_localhost_dev_origin(env):
    client, _ = env

    response = client.options(
        "/api/vendors/",
        headers={
            "Origin": "http://localhost:5173",
            "Access-Control-Request-Method": "GET",
            "Access-Control-Request-Headers": "authorization",
        },
    )

    assert response.status_code == 200
    assert response.headers["access-control-allow-origin"] == "http://localhost:5173"


def test_cors_allows_localhost_on_any_port(env):
    client, _ = env

    response = client.get(
        "/api/health",
        headers={"Origin": "http://localhost:54321"},
    )

    assert response.headers["access-control-allow-origin"] == "http://localhost:54321"


def test_cors_rejects_unknown_origin(env):
    client, _ = env

    response = client.options(
        "/api/vendors/",
        headers={
            "Origin": "https://kotu-site.example",
            "Access-Control-Request-Method": "GET",
        },
    )

    assert "access-control-allow-origin" not in response.headers


# ---------------------------------------------------------- GET /vendors/me


def test_vendor_me_returns_own_profile(env):
    client, _ = env
    headers, vendor_id = make_vendor(client, "5550000001")

    response = client.get("/api/vendors/me", headers=headers)

    assert response.status_code == 200
    assert response.json()["id"] == vendor_id
    assert response.json()["company_name"] == "Test Halı Yıkama"


def test_vendor_me_returns_each_vendors_own_profile(env):
    client, _ = env
    headers_a, id_a = make_vendor(client, "5550000001", "A Halı")
    headers_b, id_b = make_vendor(client, "5550000002", "B Halı")

    assert client.get("/api/vendors/me", headers=headers_a).json()["id"] == id_a
    assert client.get("/api/vendors/me", headers=headers_b).json()["id"] == id_b


def test_vendor_me_404_when_profile_not_created_yet(env):
    client, _ = env
    register(client, "5550000003", "/api/users/vendor")
    headers = login_headers(client, "5550000003")

    response = client.get("/api/vendors/me", headers=headers)

    assert response.status_code == 404


def test_vendor_me_requires_vendor_role(env):
    client, _ = env
    customer = make_customer(client, "5550000004")

    assert client.get("/api/vendors/me").status_code == 401
    assert client.get("/api/vendors/me", headers=customer).status_code == 403


def test_get_vendor_by_id_still_works_and_is_public(env):
    client, _ = env
    _, vendor_id = make_vendor(client, "5550000005")

    response = client.get(f"/api/vendors/{vendor_id}")

    assert response.status_code == 200
    assert response.json()["id"] == vendor_id


# ------------------------------------------------------------ vendor-services


def test_vendor_service_post_requires_authentication_and_vendor_role(env):
    client, _ = env
    customer = make_customer(client, "5550000010")
    body = {"vendor_id": 1, "carpet_type_id": 1, "price_per_sqm": 100}

    assert client.post("/api/vendor-services/", json=body).status_code == 401
    assert (
        client.post("/api/vendor-services/", json=body, headers=customer).status_code
        == 403
    )


def test_vendor_can_add_price_to_own_vendor(env):
    client, _ = env
    headers, vendor_id = make_vendor(client, "5550000011")

    response = client.post(
        "/api/vendor-services/",
        headers=headers,
        json={"vendor_id": vendor_id, "carpet_type_id": 1, "price_per_sqm": 120},
    )

    assert response.status_code == 200
    assert response.json()["vendor_id"] == vendor_id
    assert response.json()["price_per_sqm"] == 120.0

    # Müşteri fiyat listesini tokensiz görebilir (GET herkese açık).
    listing = client.get(f"/api/vendor-services/{vendor_id}")
    assert listing.status_code == 200
    assert [item["carpet_type_id"] for item in listing.json()] == [1]


def test_vendor_cannot_add_price_to_another_vendor(env):
    client, _ = env
    headers_a, _ = make_vendor(client, "5550000012", "A Halı")
    _, vendor_b_id = make_vendor(client, "5550000013", "B Halı")

    response = client.post(
        "/api/vendor-services/",
        headers=headers_a,
        json={"vendor_id": vendor_b_id, "carpet_type_id": 1, "price_per_sqm": 1},
    )

    assert response.status_code == 403
    assert client.get(f"/api/vendor-services/{vendor_b_id}").json() == []


def test_vendor_service_rejects_negative_price(env):
    client, _ = env
    headers, vendor_id = make_vendor(client, "5550000014")

    response = client.post(
        "/api/vendor-services/",
        headers=headers,
        json={"vendor_id": vendor_id, "carpet_type_id": 1, "price_per_sqm": -50},
    )

    assert response.status_code == 422


# ------------------------------------------------------------- extra-services


def extra_body(vendor_id):
    return {
        "vendor_id": vendor_id,
        "extra_service_id": 1,
        "pricing_unit": "fixed",
        "unit_price": 100,
    }


def test_extra_service_write_requires_authentication_and_vendor_role(env):
    client, _ = env
    customer = make_customer(client, "5550000020")

    assert client.post("/api/extra-services/", json=extra_body(1)).status_code == 401
    assert (
        client.post(
            "/api/extra-services/", json=extra_body(1), headers=customer
        ).status_code
        == 403
    )
    assert (
        client.patch("/api/extra-services/1/active?is_active=false").status_code == 401
    )
    assert (
        client.patch(
            "/api/extra-services/1/active?is_active=false", headers=customer
        ).status_code
        == 403
    )


def test_vendor_can_create_and_toggle_own_extra_service(env):
    client, _ = env
    headers, vendor_id = make_vendor(client, "5550000021")

    created = client.post(
        "/api/extra-services/", headers=headers, json=extra_body(vendor_id)
    )
    assert created.status_code == 201
    price_id = created.json()["price_id"]

    toggled = client.patch(
        f"/api/extra-services/{price_id}/active?is_active=false",
        headers=headers,
    )
    assert toggled.status_code == 200
    assert toggled.json()["is_active"] is False


def test_vendor_cannot_create_extra_service_for_another_vendor(env):
    client, _ = env
    headers_a, _ = make_vendor(client, "5550000022", "A Halı")
    _, vendor_b_id = make_vendor(client, "5550000023", "B Halı")

    response = client.post(
        "/api/extra-services/", headers=headers_a, json=extra_body(vendor_b_id)
    )

    assert response.status_code == 403
    assert client.get(f"/api/extra-services/vendor/{vendor_b_id}").json() == []


def test_vendor_cannot_toggle_another_vendors_extra_service(env):
    client, _ = env
    headers_a, _ = make_vendor(client, "5550000024", "A Halı")
    headers_b, vendor_b_id = make_vendor(client, "5550000025", "B Halı")
    price_id = client.post(
        "/api/extra-services/", headers=headers_b, json=extra_body(vendor_b_id)
    ).json()["price_id"]

    response = client.patch(
        f"/api/extra-services/{price_id}/active?is_active=false",
        headers=headers_a,
    )

    assert response.status_code == 404
    still_active = client.get(f"/api/extra-services/vendor/{vendor_b_id}").json()[0]
    assert still_active["is_active"] is True


def test_extra_service_reads_and_price_calculation_stay_public(env):
    client, _ = env
    headers, vendor_id = make_vendor(client, "5550000026")
    price_id = client.post(
        "/api/extra-services/", headers=headers, json=extra_body(vendor_id)
    ).json()["price_id"]

    assert client.get(f"/api/extra-services/vendor/{vendor_id}").status_code == 200
    assert client.get("/api/extra-services/1").status_code == 200

    calc = client.post(
        f"/api/extra-services/{price_id}/calculate-price",
        json={"carpet_count": 2},
    )
    assert calc.status_code == 200
    assert calc.json()["calculated_price"] == 100.0


# --------------------------------------------------------------------- stains


def test_stain_endpoints_require_authentication(env):
    client, _ = env

    assert client.get("/api/stains/order-item/1").status_code == 401
    assert client.get("/api/stains/1").status_code == 401
    assert client.post("/api/stains/order-item/1", json={"stain_type_id": 1}).status_code == 401


def test_vendor_cannot_use_customer_stain_endpoints(env):
    client, _ = env
    vendor_headers, _ = make_vendor(client, "5550000030")

    assert client.get("/api/stains/order-item/1", headers=vendor_headers).status_code == 403
    assert (
        client.post(
            "/api/stains/order-item/1", json={"stain_type_id": 1}, headers=vendor_headers
        ).status_code
        == 403
    )


def test_customer_can_add_and_read_stains_on_own_carpet(env):
    client, _ = env
    headers = make_customer(client, "5550000031")
    carpet_id = make_carpet(client, headers)
    order_item_id = make_order_item(client, headers, carpet_id)

    created = client.post(
        f"/api/stains/order-item/{order_item_id}",
        json={"stain_type_id": 1, "quantity": 2},
        headers=headers,
    )
    assert created.status_code == 201
    stain_id = created.json()["id"]
    assert created.json()["order_item_id"] == order_item_id
    assert created.json()["stain_type_id"] == 1

    listing = client.get(f"/api/stains/order-item/{order_item_id}", headers=headers)
    assert listing.status_code == 200
    assert [s["id"] for s in listing.json()] == [stain_id]

    single = client.get(f"/api/stains/{stain_id}", headers=headers)
    assert single.status_code == 200
    assert single.json()["id"] == stain_id


def test_customer_cannot_touch_another_customers_stains(env):
    client, _ = env
    owner = make_customer(client, "5550000032")
    intruder = make_customer(client, "5550000033")
    carpet_id = make_carpet(client, owner)
    order_item_id = make_order_item(client, owner, carpet_id)
    stain_id = client.post(
        f"/api/stains/order-item/{order_item_id}",
        json={"stain_type_id": 1, "quantity": 2},
        headers=owner,
    ).json()["id"]

    assert (
        client.post(
            f"/api/stains/order-item/{order_item_id}",
            json={"stain_type_id": 1},
            headers=intruder,
        ).status_code
        == 404
    )
    assert (
        client.get(f"/api/stains/order-item/{order_item_id}", headers=intruder).status_code
        == 404
    )
    assert client.get(f"/api/stains/{stain_id}", headers=intruder).status_code == 404

    # Saldırgan denemesi sahibin verisini değiştirmedi.
    assert len(client.get(f"/api/stains/order-item/{order_item_id}", headers=owner).json()) == 1


def test_stain_for_missing_carpet_returns_404(env):
    client, _ = env
    headers = make_customer(client, "5550000034")

    assert client.post(
        "/api/stains/order-item/999", json={"stain_type_id": 1}, headers=headers
    ).status_code == 404
    assert client.get("/api/stains/999", headers=headers).status_code == 404


# ----------------------------------------------------- account / role creation


def test_customer_registration_still_creates_customer_role(env):
    client, _ = env

    assert register(client, "5550000040")["roles"] == ["customer"]


def test_vendor_registration_creates_vendor_role_and_can_login(env):
    client, _ = env

    created = register(client, "5550000041", "/api/users/vendor")

    assert created["roles"] == ["vendor_owner"]
    login = client.post(
        "/api/auth/login",
        json={"phone_number": "5550000041", "password": PASSWORD},
    )
    assert login.json()["user"]["roles"] == ["vendor_owner"]


@pytest.mark.parametrize("path", ["/api/users/", "/api/users/vendor"])
def test_registration_endpoints_reject_role_field(env, path):
    client, _ = env

    response = client.post(
        path,
        json={
            "full_name": "Test Kullanıcı",
            "phone_number": "5550000042",
            "password": PASSWORD,
            "role": "admin",
        },
    )

    assert response.status_code == 422


def test_vendor_registration_rejects_duplicate_phone(env):
    client, _ = env
    register(client, "5550000043")

    response = client.post(
        "/api/users/vendor",
        json={
            "full_name": "Başka Biri",
            "phone_number": "5550000043",
            "password": PASSWORD,
        },
    )

    assert response.status_code == 409


@pytest.mark.parametrize(("super_admin", "role_code"), [(False, "admin"), (True, "super_admin")])
def test_create_admin_creates_admin_who_can_list_users(env, super_admin, role_code):
    client, TestingSession = env

    with TestingSession() as session:
        admin = create_or_promote_admin(
            session, "Platform Admin", "5550000099", "admin-parola-1", super_admin=super_admin,
        )
        assert [role.code for role in admin.roles] == [role_code]

    login = client.post(
        "/api/auth/login",
        json={"phone_number": "5550000099", "password": "admin-parola-1"},
    )
    assert login.status_code == 200
    headers = {"Authorization": f"Bearer {login.json()['access_token']}"}

    assert client.get("/api/users/", headers=headers).status_code == 200


def test_create_admin_promotes_existing_user_instead_of_duplicating(env):
    client, TestingSession = env
    register(client, "5550000098")

    with TestingSession() as session:
        admin = create_or_promote_admin(
            session, "Önemsiz", "5550000098", "admin-parola-2"
        )
        assert [role.code for role in admin.roles] == ["customer", "admin"]

    users = client.get(
        "/api/users/",
        headers={
            "Authorization": "Bearer "
            + client.post(
                "/api/auth/login",
                json={"phone_number": "5550000098", "password": "admin-parola-2"},
            ).json()["access_token"]
        },
    ).json()
    assert [u["phone_number"] for u in users].count("5550000098") == 1


def test_create_admin_rejects_weak_password(env):
    _, TestingSession = env

    with TestingSession() as session:
        with pytest.raises(ValueError):
            create_or_promote_admin(session, "Admin", "5550000097", "kisa")
