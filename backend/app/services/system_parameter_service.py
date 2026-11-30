from decimal import Decimal

from pydantic import JsonValue, ValidationError
from sqlalchemy import select, tuple_
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.orm import Session

from app.models.system_parameter import SystemParameter
from app.schemas.system_parameter import PlatformSettings, SystemParameterWrite


PLATFORM_PARAMETERS = {
    "platform.name": ("platform_name", "string", "platform"),
    "platform.support_email": ("support_email", "string", "platform"),
    "platform.support_phone": ("support_phone", "string", "platform"),
    "platform.maintenance_mode": ("maintenance_mode", "boolean", "platform"),
    "pricing.minimum_order_amount": ("minimum_order_amount", "number", "pricing"),
}


class OrderIntakePaused(Exception):
    pass


class OrderEstimateRequired(Exception):
    pass


def platform_value(field: str, value: JsonValue):
    return getattr(PlatformSettings.model_validate({field: value}), field)


def get_platform_settings(session: Session) -> PlatformSettings:
    rows = session.scalars(select(SystemParameter).where(
        SystemParameter.parameter_key.in_(PLATFORM_PARAMETERS), SystemParameter.is_active.is_(True),
    ))
    effective = {}
    for row in rows:
        field, value_type, _ = PLATFORM_PARAMETERS[row.parameter_key]
        if row.value_type == value_type:
            try:
                effective[field] = platform_value(field, row.parameter_value)
            except ValidationError:
                # Settings installed via older SQL still resolve to a safe field default.
                continue
    return PlatformSettings(**effective)


def ensure_order_intake_open(settings: PlatformSettings) -> None:
    if settings.maintenance_mode:
        raise OrderIntakePaused("Bakım nedeniyle yeni sipariş alımı geçici olarak durduruldu.")


def put_system_parameter(
    session: Session, admin_id: int, key: str, body: SystemParameterWrite, *, preserve_metadata: bool = False,
) -> SystemParameter:
    values = body.model_dump()
    if key in PLATFORM_PARAMETERS:
        field, expected_type, category = PLATFORM_PARAMETERS[key]
        if body.value_type != expected_type:
            raise ValueError(f"Bu parametrenin türü {expected_type} olmalıdır.")
        try:
            value = platform_value(field, body.parameter_value)
        except ValidationError as error:
            message = error.errors()[0]["msg"].removeprefix("Value error, ")
            raise ValueError(message) from error
        values["parameter_value"] = float(value) if isinstance(value, Decimal) else value
        values["category"] = category

    statement = insert(SystemParameter).values(parameter_key=key, updated_by=admin_id, **values)
    columns = SystemParameter.__table__.c
    changed_fields = ("parameter_value", "value_type", "is_active") if preserve_metadata else tuple(values)
    statement = statement.on_conflict_do_update(
        index_elements=[columns.parameter_key],
        set_={name: statement.excluded[name] for name in (*changed_fields, "updated_by")},
        where=tuple_(*(columns[name] for name in changed_fields)).is_distinct_from(
            tuple_(*(statement.excluded[name] for name in changed_fields)),
        ),
    ).returning(SystemParameter)
    row = session.scalar(statement)
    if row is None:
        row = session.scalar(select(SystemParameter).where(SystemParameter.parameter_key == key))
    return row


def save_platform_settings(session: Session, admin_id: int, settings: PlatformSettings) -> None:
    values = settings.model_dump(exclude_unset=True, mode="json")
    for key, (field, value_type, _) in sorted(PLATFORM_PARAMETERS.items()):
        if field in values:
            value = float(values[field]) if value_type == "number" else values[field]
            put_system_parameter(session, admin_id, key, SystemParameterWrite(
                parameter_value=value, value_type=value_type,
            ), preserve_metadata=True)
