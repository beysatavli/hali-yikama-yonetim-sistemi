import pytest
from pydantic import ValidationError

from app.schemas.vendor_resources import VehicleCreate, VehicleUpdate


@pytest.mark.parametrize("schema", [VehicleCreate, VehicleUpdate])
def test_vehicle_normalization_is_consistent_for_create_and_patch(schema):
    vehicle = schema.model_validate({
        "license_plate": " 34 abc 123 ", "brand": "  Marka  ", "model": "  Model  ",
    })
    assert vehicle.license_plate == "34ABC123"
    assert vehicle.brand == "Marka"
    assert vehicle.model == "Model"


@pytest.mark.parametrize("field,value,expected", [
    ("license_plate", "34 abc 123", "34ABC123"),
    ("brand", "  Marka  ", "Marka"),
    ("model", "  Model  ", "Model"),
    ("brand", None, None),
    ("model", None, None),
])
def test_vehicle_patch_normalizes_each_field_independently(field, value, expected):
    vehicle = VehicleUpdate.model_validate({field: value})
    assert vehicle.model_dump(exclude_unset=True) == {field: expected}


@pytest.mark.parametrize("payload", [
    {"license_plate": None}, {"license_plate": "   "}, {"license_plate": 1234},
    {"brand": "   "}, {"brand": 1234}, {"model": "   "}, {"model": []},
])
def test_invalid_vehicle_patch_fields_raise_validation_errors(payload):
    with pytest.raises(ValidationError):
        VehicleUpdate.model_validate(payload)
