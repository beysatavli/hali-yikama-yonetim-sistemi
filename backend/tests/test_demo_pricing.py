from decimal import Decimal

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient
from sqlalchemy import BigInteger, create_engine, event, text
from sqlalchemy.ext.compiler import compiles
from sqlalchemy.orm import Session
from sqlalchemy.pool import StaticPool

from app.database import Base, get_db
from app.auth.jwt import create_access_token
from app.routes.vendor_pricing import router as pricing_router
from app.routes.vendor_services import router as carpets_router
from app.routes.vendor import router as vendor_router
from app.routes.extra_services import router as extras_router
from app.models.user import User
from app.models.vendor import Vendor
from app.models.role import Role
from app.models.vendor_staff import VendorStaff, VendorStaffRole
from app.models.stain_type import StainType
from app.models.extra_service import ExtraService
from app.models.carpet_type import CarpetType
from app.models.vendor_service_area import City, District


@compiles(BigInteger, 'sqlite')
def sqlite_id(element, compiler, **kw):
    return 'INTEGER'


@pytest.fixture
def demo():
    engine = create_engine('sqlite://', connect_args={'check_same_thread': False}, poolclass=StaticPool)
    @event.listens_for(engine, 'connect')
    def foreign_keys(connection, _):
        connection.execute('PRAGMA foreign_keys=ON')
    tables = ['users', 'roles', 'user_roles', 'vendors', 'vendor_staff', 'vendor_staff_roles',
              'carpet_types', 'stain_types', 'extra_services', 'vendor_carpet_prices',
              'vendor_stain_prices', 'vendor_extra_service_prices', 'cities', 'districts', 'vendor_service_areas']
    Base.metadata.create_all(engine, tables=[Base.metadata.tables[name] for name in tables])
    with Session(engine) as db:
        db.add_all([User(id=i, full_name=f'User {i}', phone_number=f'test-{i}', password_hash='unused') for i in [10, 20, 30, 40]])
        db.add_all([Role(code=r, name=r) for r in ['vendor_owner', 'vendor_manager', 'operations_staff', 'customer']])
        db.commit()
        db.add_all([Vendor(id=7, owner_user_id=10, company_name='Firma A', phone_number='test-a', status='approved'),
                    Vendor(id=9, owner_user_id=20, company_name='Firma B', phone_number='test-b', status='approved')])
        db.add_all([StainType(id=2, code='tea', name='Çay'), ExtraService(id=3, code='odor', name='Koku giderme'),
                    CarpetType(id=4, code='wool', name='Yün'), City(id=1, plate_code='34', name='İstanbul')])
        db.commit()
        db.add(District(id=8, city_id=1, name='Kadıköy'))
        db.add_all([VendorStaff(id=1, vendor_id=7, user_id=30), VendorStaff(id=2, vendor_id=7, user_id=40)])
        db.commit()
        db.add_all([VendorStaffRole(staff_id=1, role_code='vendor_manager', assigned_by=10),
                    VendorStaffRole(staff_id=2, role_code='operations_staff', assigned_by=10)])
        db.commit()
    app = FastAPI()
    for router in [pricing_router, carpets_router, vendor_router, extras_router]:
        app.include_router(router)
    def db_override():
        with Session(engine) as db:
            yield db
    app.dependency_overrides[get_db] = db_override
    with TestClient(app) as client:
        yield client, engine
    engine.dispose()


def auth(user=10, role='vendor_owner'):
    return {'Authorization': 'Bearer ' + create_access_token({'user_id': user, 'roles': [role]})}


@pytest.mark.parametrize('kind,catalog_id', [('stains', 2), ('extras', 3), ('areas', 8)])
def test_full_price_lifecycle_persistence_and_isolation(demo, kind, catalog_id):
    c, engine = demo
    path = f'/api/vendor-pricing/7/{kind}'
    data = {'catalog_id': catalog_id, 'unit_price': 125.50, 'pricing_unit': 'per_stain'}
    if kind == 'areas':
        data = {'catalog_id': catalog_id, 'pickup_fee': 25, 'delivery_fee': 40, 'return_fee': 10}
    catalog = c.get(path + '/catalog', headers=auth())
    assert catalog.status_code == 200 and catalog.json()[0]['id'] == catalog_id
    response = c.post(path, headers=auth(), json=data)
    assert response.status_code == 201, response.text
    price_id = response.json()['id']
    assert c.post(path, headers=auth(), json=data).status_code == 409
    assert c.get(path, headers=auth()).json()[0]['catalog_id'] == catalog_id
    other = f'/api/vendor-pricing/9/{kind}'
    assert c.get(other, headers=auth(20)).json() == []
    assert c.patch(other + f'/{price_id}', headers=auth(20), json={'is_active': False}).status_code == 404
    assert c.delete(other + f'/{price_id}', headers=auth(20)).status_code == 404
    assert c.get(path, headers=auth(20)).status_code == 403
    updated = {'pickup_fee': 30, 'delivery_fee': 50, 'return_fee': 15} if kind == 'areas' else {'unit_price': 140, 'pricing_unit': 'per_sqm'}
    assert c.patch(path + f'/{price_id}', headers=auth(30, 'vendor_manager'), json=updated).status_code == 200
    for active in [False, False, True]:
        result = c.patch(path + f'/{price_id}', headers=auth(), json={'is_active': active})
        assert result.status_code == 200
        reloaded = c.get(path, headers=auth()).json()[0]
        assert reloaded['is_active'] is active
        for key, value in updated.items():
            assert reloaded[key] == value
    assert c.delete(path + f'/{price_id}', headers=auth()).status_code == 204
    assert c.get(path, headers=auth()).json() == []
    assert c.delete(path + f'/{price_id}', headers=auth()).status_code == 404
    assert c.post(path, headers=auth(), json=data).status_code == 201


def test_carpet_existing_contracts_and_real_delete(demo, monkeypatch):
    c, engine = demo
    monkeypatch.setattr('app.routes.vendor_services.engine', engine)
    data = {'vendor_id': 7, 'carpet_type_id': 4, 'price_per_sqm': 140}
    r = c.post('/api/vendor-services/', headers=auth(), json=data)
    assert r.status_code == 200
    price_id = r.json()['id']
    assert c.post('/api/vendor-services/', headers=auth(), json=data).status_code == 409
    assert c.patch(f'/api/vendor-services/{price_id}?price_per_sqm=160', headers=auth()).json()['price_per_sqm'] == 160
    assert c.patch(f'/api/vendor-services/{price_id}/status', headers=auth(), json={'is_active': False}).status_code == 200
    assert c.get('/api/vendor-services/7').json() == []
    assert c.get('/api/vendor-services/manage/7', headers=auth()).json()[0]['is_active'] is False
    assert c.delete(f'/api/vendor-services/{price_id}', headers=auth(20)).status_code == 403
    assert c.delete(f'/api/vendor-services/{price_id}', headers=auth()).status_code == 204
    assert c.get('/api/vendor-services/manage/7', headers=auth()).json() == []
    assert c.post('/api/vendor-services/', headers=auth(), json=data).status_code == 200


def test_minimum_and_accessible_firms(demo):
    c, engine = demo
    assert [v['id'] for v in c.get('/api/vendors/accessible', headers=auth()).json()] == [7]
    assert [v['id'] for v in c.get('/api/vendors/accessible', headers=auth(30, 'vendor_manager')).json()] == [7]
    assert [v['id'] for v in c.get('/api/vendors/accessible', headers=auth(40, 'operations_staff')).json()] == [7]
    path = '/api/vendors/7/minimum-order'
    assert c.patch(path, headers=auth(20), json={'minimum_order_amount': 10}).status_code == 403
    assert c.patch(path, headers=auth(40, 'operations_staff'), json={'minimum_order_amount': 10}).status_code == 403
    r = c.patch(path, headers=auth(30, 'vendor_manager'), json={'minimum_order_amount': 350.75})
    assert r.status_code == 200 and r.json()['minimum_order_amount'] == 350.75
    with Session(engine) as db:
        assert db.get(Vendor, 7).minimum_order_amount == Decimal('350.75')
        assert db.get(Vendor, 9).minimum_order_amount == 0
    with Session(engine) as db:
        db.add(Vendor(id=12, owner_user_id=10, company_name='Firma C', phone_number='test-c', status='approved'))
        db.commit()
    assert [v['id'] for v in c.get('/api/vendors/accessible', headers=auth()).json()] == [7, 12]


@pytest.mark.parametrize('amount', [-1, 'NaN', 'Infinity', 1.123, None, 10000000000])
def test_bad_amounts(demo, amount):
    c, _ = demo
    assert c.patch('/api/vendors/7/minimum-order', headers=auth(), json={'minimum_order_amount': amount}).status_code == 422
    assert c.post('/api/vendor-pricing/7/stains', headers=auth(), json={'catalog_id': 2, 'unit_price': amount}).status_code == 422


def test_validation_auth_missing_and_delete_reference(demo):
    c, engine = demo
    path = '/api/vendor-pricing/7/extras'
    assert c.get(path).status_code in [401, 403]
    assert c.get(path, headers=auth(20, 'customer')).status_code == 403
    assert c.post(path, headers=auth(), json={'catalog_id': 999, 'unit_price': 1}).status_code == 404
    assert c.post(path, headers=auth(), json={'catalog_id': 3, 'pricing_unit': 'bad'}).status_code == 422
    r = c.post(path, headers=auth(), json={'catalog_id': 3, 'unit_price': 80})
    price_id = r.json()['id']
    for body in [{}, {'unit_price': None}, {'is_active': 'false'}, {'pickup_fee': 10}, {'is_active': None}]:
        assert c.patch(f'{path}/{price_id}', headers=auth(), json=body).status_code == 422
    with engine.begin() as db:
        db.execute(text('CREATE TABLE price_reference (id INTEGER PRIMARY KEY, price_id INTEGER REFERENCES vendor_extra_service_prices(id) ON DELETE RESTRICT)'))
        db.execute(text('INSERT INTO price_reference (price_id) VALUES (:id)'), {'id': price_id})
    assert c.delete(f'{path}/{price_id}', headers=auth()).status_code == 409
    assert c.get(path, headers=auth()).json()[0]['id'] == price_id
    assert c.patch(f'{path}/{price_id}', headers=auth(), json={'is_active': False}).status_code == 200


def test_existing_extra_service_api_sees_new_prices(demo):
    c, _ = demo
    response = c.post('/api/vendor-pricing/7/extras', headers=auth(), json={
        'catalog_id': 3, 'unit_price': 80, 'pricing_unit': 'per_carpet'
    })
    price_id = response.json()['id']
    public = c.get('/api/extra-services/vendor/7').json()
    assert public[0]['price_id'] == price_id and public[0]['unit_price'] == 80
    amount = c.post(f'/api/extra-services/{price_id}/calculate-price', json={'carpet_count': 2})
    assert amount.json()['calculated_price'] == 160
    c.patch(f'/api/vendor-pricing/7/extras/{price_id}', headers=auth(), json={'is_active': False})
    assert c.get('/api/extra-services/vendor/7').json() == []
    assert c.post(f'/api/extra-services/{price_id}/calculate-price', json={'carpet_count': 2}).status_code == 404
