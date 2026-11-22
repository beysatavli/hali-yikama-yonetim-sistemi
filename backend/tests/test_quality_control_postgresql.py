import pytest
from sqlalchemy import inspect, text
from sqlalchemy.exc import DBAPIError

from app.models.quality_control import QualityControlRecord
from test_appointments_postgresql import pg_booking, pg_client  # noqa: F401
from test_facility_quotes_postgresql import checked, facility  # noqa: F401
from test_order_operations_postgresql import add_staff, change_status
from test_payments_postgresql import apply, begin, bind, decide_quote, provider_result
from test_transport_postgresql import pg_logistics, pg_sessions  # noqa: F401
from test_transport_tasks import headers


PASSED_CHECK = {
    "overall_result": "passed",
    "odor_result": "acceptable",
    "moisture_result": "dry",
    "physical_condition_result": "unchanged",
}


def test_quality_review_records_rework_and_reinspection_per_carpet(facility, pg_client, pg_sessions):
    data, client = facility, pg_client
    path = f"/api/order-items/{data['items'][0]}/quality-checks"
    other_item = f"/api/order-items/{data['items'][1]}/quality-checks"
    owner = headers(data["owner"], "vendor_owner")
    customer = headers(data["customer"], "customer")
    outside_firm = headers(data["customer"], "vendor_manager")
    with pg_sessions() as session:
        operations_id = add_staff(session, data, "operations_staff")
        quality_id = add_staff(session, data, "quality_control")
        session.commit()
    operator = headers(operations_id, "operations_staff")
    quality = headers(quality_id, "quality_control")

    assert client.get(path).status_code == 401
    assert client.get(path, headers=customer).status_code == 403
    assert client.get(path, headers=outside_firm).status_code == 404
    assert client.post(path, headers=outside_firm, json=PASSED_CHECK).status_code == 404
    assert client.post(path, headers=quality, json=PASSED_CHECK).status_code == 409
    assert checked(client.get(path, headers=operator))["items"] == []

    decide_quote(client, data)
    apply(pg_sessions, provider_result(bind(pg_sessions, begin(pg_sessions, data))))
    for status in ("washing", "washed", "drying"):
        checked(change_status(client, data, operator, status))
    checked(change_status(client, data, quality, "quality_control"))

    assert client.post(path, headers=operator, json=PASSED_CHECK).status_code == 403
    assert client.post(path, headers=quality, json=PASSED_CHECK | {"checked_by": data["owner"]}).status_code == 422
    incomplete = PASSED_CHECK | {"overall_result": "rework_required", "moisture_result": "damp"}
    assert client.post(path, headers=quality, json=incomplete).status_code == 422
    assert client.post(path, headers=quality, json=incomplete | {"rework_reason": "  "}).status_code == 422
    response = client.post(path, headers=quality, json=incomplete | {"rework_reason": "  Halı nemli.  "})
    first = checked(response, 201)
    assert response.headers["Cache-Control"] == "private, no-store"
    assert first["checked_by"] == quality_id
    assert first["order_item_id"] == data["items"][0]
    assert first["rework_reason"] == "Halı nemli."
    assert first["checked_at"]
    assert checked(client.get(f"/api/orders/{data['order']}", headers=customer))["status"] == "quality_control"
    assert checked(client.get(other_item, headers=quality))["items"] == []

    checked(change_status(client, data, quality, "rework"))
    assert client.post(path, headers=quality, json=PASSED_CHECK).status_code == 409
    for status in ("washing", "washed", "drying"):
        checked(change_status(client, data, operator, status))
    checked(change_status(client, data, quality, "quality_control"))
    repeat = checked(client.post(path, headers=quality, json=PASSED_CHECK | {"notes": "Tekrar kurutuldu."}), 201)
    assert repeat["id"] != first["id"]
    assert repeat["overall_result"] == "passed" and repeat["rework_reason"] is None
    assert repeat["stain_result"] == "not_applicable"
    assert repeat["extra_services_verified"] is False

    first_page = checked(client.get(path, headers=owner, params={"limit": 1}))
    assert first_page == {"items": [repeat], "offset": 0, "limit": 1, "has_more": True}
    last_page = checked(client.get(path, headers=operator, params={"limit": 1, "offset": 1}))
    assert last_page == {"items": [first], "offset": 1, "limit": 1, "has_more": False}

    with pg_sessions() as session:
        with pytest.raises(DBAPIError, match="Kalite kontrol geçmişi değiştirilemez"):
            session.execute(text("UPDATE quality_control_records SET notes = :note WHERE id = :id"),
                            {"note": "Geçmiş düzenleme denemesi.", "id": first["id"]})
        session.rollback()
    assert checked(client.get(path, headers=owner))["items"] == [repeat, first]


def test_quality_control_model_matches_sql_61(pg_sessions):
    table = QualityControlRecord.__table__
    with pg_sessions() as session:
        inspector = inspect(session.connection())
        actual = {column["name"]: column for column in inspector.get_columns(table.name)}
        assert set(actual) == {column.name for column in table.columns}
        for column in table.columns:
            assert column.nullable == actual[column.name]["nullable"]
            dialect = session.get_bind().dialect
            assert column.type.compile(dialect=dialect) == actual[column.name]["type"].compile(dialect=dialect)
