from test_security_integration import env, make_vendor  # noqa: F401


def test_invalid_profile_fields_return_422_and_do_not_change_saved_data(env):
    client, _ = env
    owner, vendor_id = make_vendor(client, '5553000001')
    original = client.get('/api/vendors/me', headers=owner).json()
    for payload in [
        {'company_name': None}, {'phone_number': None},
        {'company_name': '  '}, {'company_name': ' a '},
        {'phone_number': '  '}, {'email': ''}, {'email': '  '},
    ]:
        response = client.patch(f'/api/vendors/{vendor_id}/profile', headers=owner, json=payload)
        assert response.status_code == 422, (payload, response.text)
    assert client.get('/api/vendors/me', headers=owner).json() == original


def test_partial_profile_update_preserves_omitted_fields_and_allows_email_clear(env):
    client, _ = env
    owner, vendor_id = make_vendor(client, '5553000002')
    original = client.get('/api/vendors/me', headers=owner).json()
    response = client.patch(f'/api/vendors/{vendor_id}/profile', headers=owner,
                            json={'company_name': '  Güncel Firma  ', 'email': None})
    assert response.status_code == 200, response.text
    reloaded = client.get('/api/vendors/me', headers=owner).json()
    assert reloaded['company_name'] == 'Güncel Firma'
    assert reloaded['email'] is None
    assert reloaded['phone_number'] == original['phone_number']
