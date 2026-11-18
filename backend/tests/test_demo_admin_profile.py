from datetime import datetime, timezone

from app.auth.jwt import create_access_token
from app.models.vendor import Vendor
from test_security_integration import env, make_vendor  # noqa: F401
from test_demo_pricing import demo, auth  # noqa: F401


def test_admin_list_includes_pending_and_rechecks_actual_admin_role(env):
    client, sessions = env
    owner, approved_id = make_vendor(client, '5554000001')
    with sessions() as db:
        approved = db.get(Vendor, approved_id)
        db.add(Vendor(owner_user_id=approved.owner_user_id, company_name='Bekleyen Demo',
                      phone_number='5554000002', status='pending', submitted_at=datetime.now(timezone.utc)))
        db.commit()
    token = create_access_token({'user_id': 99999, 'roles': ['admin']})
    admin = {'Authorization': f'Bearer {token}'}
    assert client.get('/api/vendors/admin').status_code == 401
    assert client.get('/api/vendors/admin', headers=owner).status_code == 403
    listed = client.get('/api/vendors/admin', headers=admin)
    assert listed.status_code == 200, listed.text
    assert {v['status'] for v in listed.json()} == {'approved', 'pending'}
    assert {v['status'] for v in client.get('/api/vendors/').json()} == {'approved'}
    pending = next(v for v in listed.json() if v['status'] == 'pending')
    reviewed = client.patch(f"/api/vendors/{pending['id']}/review", headers=admin,
                            json={'status': 'approved', 'review_note': 'Demo kontrolü'})
    assert reviewed.status_code == 200, reviewed.text
    assert all(v['status'] == 'approved' for v in client.get('/api/vendors/admin', headers=admin).json())
    with sessions() as db:
        user_id = db.get(Vendor, approved_id).owner_user_id
    stale = create_access_token({'user_id': user_id, 'roles': ['admin']})
    assert client.get('/api/vendors/admin', headers={'Authorization': f'Bearer {stale}'}).status_code == 403
    assert client.patch(f"/api/vendors/{approved_id}/review", headers={'Authorization': f'Bearer {stale}'},
                        json={'status': 'rejected'}).status_code == 403


def test_profile_targets_selected_firm_and_persists_without_cross_firm_change(demo):
    client, engine = demo
    from sqlalchemy.orm import Session
    with Session(engine) as db:
        db.add(Vendor(id=12, owner_user_id=10, company_name='İkinci Firma', phone_number='second', status='approved'))
        db.commit()
    result = client.patch('/api/vendors/12/profile', headers=auth(), json={
        'company_name': 'Güncel İkinci Firma', 'phone_number': '5554000003',
        'email': 'demo@example.test', 'description': 'Kalıcı açıklama',
    })
    assert result.status_code == 200, result.text
    with Session(engine) as db:
        assert db.get(Vendor, 12).company_name == 'Güncel İkinci Firma'
        assert db.get(Vendor, 12).description == 'Kalıcı açıklama'
        assert db.get(Vendor, 7).company_name == 'Firma A'
    assert client.patch('/api/vendors/7/profile', headers=auth(30, 'vendor_manager'),
                        json={'description': 'Yönetici kaydı'}).status_code == 200
    for headers in [auth(20), auth(40, 'operations_staff')]:
        assert client.patch('/api/vendors/7/profile', headers=headers, json={'company_name': 'Yetkisiz'}).status_code == 403
    assert client.patch('/api/vendors/7/profile', headers=auth(), json={'company_name': None}).status_code == 422
