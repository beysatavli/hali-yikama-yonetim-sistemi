"""Gerçek (SQLite bellek içi) veritabanı ile uçtan uca güvenlik/yetki testleri.

Diğer testlerin aksine burada servis/repository'ler mock'lanmaz: kayıt, giriş,
firma profili, fiyat, halı, leke akışları gerçek bir veritabanı üzerinden
çalışır. Gerçek PostgreSQL'e dokunulmaz.
"""

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from app.database import Base, get_db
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
from app.scripts.create_admin import create_or_promote_admin


@pytest.fixture()
def env(monkeypatch):
    engine = create_engine(
        "sqlite://",
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
    )
    Base.metadata.create_all(engine)
    TestingSession = sessionmaker(bind=engine, autoflush=False)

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
            "address": "İstanbul, Kadıköy",
            "latitude": 41.0,
            "longitude": 29.0,
        },
    )
    assert response.status_code == 201, response.text
    return headers, response.json()["id"]


def make_carpet(client, headers):
    response = client.post("/api/carpets/", headers=headers, json={})
    assert response.status_code == 201, response.text
    return response.json()["id"]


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
    body = {"vendor_id": 1, "fabric_type": "Yün", "price_per_sqm": 100}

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
        json={"vendor_id": vendor_id, "fabric_type": "Yün", "price_per_sqm": 120},
    )

    assert response.status_code == 200
    assert response.json()["vendor_id"] == vendor_id
    assert response.json()["price_per_sqm"] == 120.0

    # Müşteri fiyat listesini tokensiz görebilir (GET herkese açık).
    listing = client.get(f"/api/vendor-services/{vendor_id}")
    assert listing.status_code == 200
    assert [item["fabric_type"] for item in listing.json()] == ["Yün"]


def test_vendor_cannot_add_price_to_another_vendor(env):
    client, _ = env
    headers_a, _ = make_vendor(client, "5550000012", "A Halı")
    _, vendor_b_id = make_vendor(client, "5550000013", "B Halı")

    response = client.post(
        "/api/vendor-services/",
        headers=headers_a,
        json={"vendor_id": vendor_b_id, "fabric_type": "Yün", "price_per_sqm": 1},
    )

    assert response.status_code == 403
    assert client.get(f"/api/vendor-services/{vendor_b_id}").json() == []


@pytest.mark.parametrize("price", [0, -50])
def test_vendor_service_rejects_non_positive_price(env, price):
    client, _ = env
    headers, vendor_id = make_vendor(client, "5550000014")

    response = client.post(
        "/api/vendor-services/",
        headers=headers,
        json={"vendor_id": vendor_id, "fabric_type": "Yün", "price_per_sqm": price},
    )

    assert response.status_code == 422


# ------------------------------------------------------------- extra-services


def extra_body(vendor_id, name="Antibakteriyel İşlem"):
    return {
        "vendor_id": vendor_id,
        "name": name,
        "pricing_type": "fixed",
        "price": 100,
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
    service_id = created.json()["id"]

    toggled = client.patch(
        f"/api/extra-services/{service_id}/active?is_active=false",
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
    service_id = client.post(
        "/api/extra-services/", headers=headers_b, json=extra_body(vendor_b_id)
    ).json()["id"]

    response = client.patch(
        f"/api/extra-services/{service_id}/active?is_active=false",
        headers=headers_a,
    )

    assert response.status_code == 404
    still_active = client.get(f"/api/extra-services/{service_id}").json()
    assert still_active["is_active"] is True


def test_extra_service_reads_and_price_calculation_stay_public(env):
    client, _ = env
    headers, vendor_id = make_vendor(client, "5550000026")
    service_id = client.post(
        "/api/extra-services/", headers=headers, json=extra_body(vendor_id)
    ).json()["id"]

    assert client.get(f"/api/extra-services/vendor/{vendor_id}").status_code == 200
    assert client.get(f"/api/extra-services/{service_id}").status_code == 200

    calc = client.post(
        f"/api/extra-services/{service_id}/calculate-price",
        json={"carpet_count": 2},
    )
    assert calc.status_code == 200
    assert calc.json()["calculated_price"] == 100.0


# --------------------------------------------------------------------- stains


def stain_body(carpet_id):
    return {"carpet_id": carpet_id, "stain_type": "Kahve", "quantity": 2}


def test_stain_endpoints_require_authentication(env):
    client, _ = env

    assert client.get("/api/stains/carpet/1").status_code == 401
    assert client.get("/api/stains/1").status_code == 401
    assert client.post("/api/stains/", json=stain_body(1)).status_code == 401


def test_vendor_cannot_use_customer_stain_endpoints(env):
    client, _ = env
    vendor_headers, _ = make_vendor(client, "5550000030")

    assert client.get("/api/stains/carpet/1", headers=vendor_headers).status_code == 403
    assert (
        client.post(
            "/api/stains/", json=stain_body(1), headers=vendor_headers
        ).status_code
        == 403
    )


def test_customer_can_add_and_read_stains_on_own_carpet(env):
    client, _ = env
    headers = make_customer(client, "5550000031")
    carpet_id = make_carpet(client, headers)

    created = client.post("/api/stains/", json=stain_body(carpet_id), headers=headers)
    assert created.status_code == 200
    stain_id = created.json()["id"]
    assert created.json()["carpet_id"] == carpet_id
    assert created.json()["stain_type"] == "Kahve"

    listing = client.get(f"/api/stains/carpet/{carpet_id}", headers=headers)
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
    stain_id = client.post(
        "/api/stains/", json=stain_body(carpet_id), headers=owner
    ).json()["id"]

    assert (
        client.post(
            "/api/stains/", json=stain_body(carpet_id), headers=intruder
        ).status_code
        == 404
    )
    assert (
        client.get(f"/api/stains/carpet/{carpet_id}", headers=intruder).status_code
        == 404
    )
    assert client.get(f"/api/stains/{stain_id}", headers=intruder).status_code == 404

    # Saldırgan denemesi sahibin verisini değiştirmedi.
    assert len(client.get(f"/api/stains/carpet/{carpet_id}", headers=owner).json()) == 1


def test_stain_for_missing_carpet_returns_404(env):
    client, _ = env
    headers = make_customer(client, "5550000034")

    assert client.post("/api/stains/", json=stain_body(999), headers=headers).status_code == 404
    assert client.get("/api/stains/999", headers=headers).status_code == 404


# ----------------------------------------------------- account / role creation


def test_customer_registration_still_creates_customer_role(env):
    client, _ = env

    assert register(client, "5550000040")["role"] == "customer"


def test_vendor_registration_creates_vendor_role_and_can_login(env):
    client, _ = env

    created = register(client, "5550000041", "/api/users/vendor")

    assert created["role"] == "vendor"
    login = client.post(
        "/api/auth/login",
        json={"phone_number": "5550000041", "password": PASSWORD},
    )
    assert login.json()["user"]["role"] == "vendor"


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


def test_create_admin_creates_admin_who_can_list_users(env):
    client, TestingSession = env

    with TestingSession() as session:
        admin = create_or_promote_admin(
            session, "Platform Admin", "5550000099", "admin-parola-1"
        )
        assert admin.role == "admin"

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
        assert admin.role == "admin"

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
