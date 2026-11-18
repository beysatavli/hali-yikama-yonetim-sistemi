from decimal import Decimal
from unittest.mock import patch

import pytest
from fastapi import FastAPI, HTTPException
from fastapi.testclient import TestClient
from sqlalchemy import create_engine, text
from sqlalchemy.orm import Session
from sqlalchemy.pool import StaticPool

from app.auth.jwt import create_access_token
from app.database import get_db
from app.routes.vendor_services import router
from app.services.vendor_service_price import VendorServicePrice


@pytest.fixture
def setup():
    engine = create_engine('sqlite://', connect_args={'check_same_thread': False}, poolclass=StaticPool)
    with engine.begin() as conn:
        conn.execute(text('''CREATE TABLE vendor_carpet_prices (
            id INTEGER PRIMARY KEY, vendor_id INTEGER NOT NULL,
            carpet_type_id INTEGER NOT NULL, price_per_sqm NUMERIC NOT NULL,
            is_active BOOLEAN NOT NULL DEFAULT 1,
            created_at DATETIME DEFAULT CURRENT_TIMESTAMP,
            updated_at DATETIME DEFAULT CURRENT_TIMESTAMP,
            UNIQUE(vendor_id, carpet_type_id))'''))
        conn.execute(text('''INSERT INTO vendor_carpet_prices
            (id, vendor_id, carpet_type_id, price_per_sqm) VALUES (11, 1, 1, 140), (12, 2, 1, 150)'''))
    app = FastAPI()
    app.include_router(router)
    def db():
        with Session(engine) as session:
            yield session
    app.dependency_overrides[get_db] = db
    with TestClient(app) as client:
        yield client, engine
    engine.dispose()


def auth(role='vendor_owner'):
    return {'Authorization': 'Bearer ' + create_access_token({'user_id': 10, 'roles': [role]})}


def owned(session, user_id, vendor_id=None):
    if vendor_id != 1:
        raise HTTPException(status_code=403, detail='Yetkisiz firma')
    return 1


def test_deactivate_reload_reactivate_and_price_unchanged(setup):
    client, engine = setup
    with patch('app.routes.vendor_services.get_active_vendor_id_for_user', side_effect=owned), patch('app.routes.vendor_services.engine', engine):
        for active in [False, False, True]:
            response = client.patch('/api/vendor-services/11/status', json={'is_active': active}, headers=auth())
            assert response.status_code == 200
            assert response.json()['is_active'] is active
            assert response.json()['price_per_sqm'] == 140
            management = client.get('/api/vendor-services/manage/1', headers=auth()).json()
            assert management[0]['is_active'] is active
            public = client.get('/api/vendor-services/1').json()
            assert len(public) == (1 if active else 0)
            with Session(engine) as session:
                service = VendorServicePrice.get_service_by_id(session, 11)
                assert service.is_active is active
                assert service.price_per_sqm == Decimal('140.00')


def test_access_controls_and_missing_record(setup):
    client, engine = setup
    with patch('app.routes.vendor_services.get_active_vendor_id_for_user', side_effect=owned):
        assert client.patch('/api/vendor-services/11/status', json={'is_active': False}).status_code in [401, 403]
        assert client.patch('/api/vendor-services/11/status', json={'is_active': False}, headers=auth('customer')).status_code == 403
        assert client.patch('/api/vendor-services/12/status', json={'is_active': False}, headers=auth()).status_code == 403
        assert client.get('/api/vendor-services/manage/2', headers=auth()).status_code == 403
        assert client.get('/api/vendor-services/manage/1').status_code in [401, 403]
        assert client.patch('/api/vendor-services/999/status', json={'is_active': False}, headers=auth()).status_code == 404
    with Session(engine) as session:
        assert VendorServicePrice.get_service_by_id(session, 12).is_active is True


@pytest.mark.parametrize('body', [{}, {'is_active': None}, {'is_active': 'false'}, {'is_active': 0}])
def test_status_requires_boolean(setup, body):
    client, _ = setup
    assert client.patch('/api/vendor-services/11/status', json=body, headers=auth()).status_code == 422


def test_existing_create_and_price_update(setup):
    client, engine = setup
    with patch('app.routes.vendor_services.get_active_vendor_id_for_user', side_effect=owned):
        response = client.patch('/api/vendor-services/11?price_per_sqm=160', headers=auth())
        assert response.status_code == 200
        assert response.json()['price_per_sqm'] == 160
        response = client.post('/api/vendor-services/', json={'vendor_id': 1, 'carpet_type_id': 2, 'price_per_sqm': 180}, headers=auth())
        assert response.status_code == 200
        assert response.json()['price_per_sqm'] == 180
