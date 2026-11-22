from uuid import UUID

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models.subscription import SubscriptionPlan
from app.schemas.subscription import PlanCreate, PlanPage, PlanRead
from app.services.admin_audit_service import record_admin_action


def get_plan(session: Session, plan_id: int, *, lock: bool = False) -> SubscriptionPlan:
    row = session.get(SubscriptionPlan, plan_id, with_for_update=lock)
    if row is None:
        raise LookupError("Abonelik paketi bulunamadı.")
    return row


def list_plans(session: Session, is_active: bool | None, offset: int, limit: int) -> PlanPage:
    statement = select(SubscriptionPlan)
    if is_active is not None:
        statement = statement.where(SubscriptionPlan.is_active == is_active)
    rows = session.scalars(statement.order_by(SubscriptionPlan.id.desc()).offset(offset).limit(limit + 1)).all()
    return PlanPage(items=rows[:limit], has_more=len(rows) > limit)


def create_plan(session: Session, data: PlanCreate, admin_id: int, request_id: UUID) -> PlanRead:
    row = SubscriptionPlan(**data.model_dump())
    session.add(row)
    session.flush()
    record_admin_action(
        session, actor_id=admin_id, action_type="subscription_plan_created",
        resource_type="subscription_plan", resource_id=row.id, summary="Abonelik paketi oluşturuldu.",
        details={"is_active": row.is_active}, request_id=request_id,
    )
    result = PlanRead.model_validate(row)
    session.commit()
    return result


def update_plan(session: Session, plan_id: int, values: dict, admin_id: int, request_id: UUID) -> PlanRead:
    row = get_plan(session, plan_id, lock=True)
    changes = {name: value for name, value in values.items() if getattr(row, name) != value}
    if not changes:
        return PlanRead.model_validate(row)
    for name, value in changes.items():
        setattr(row, name, value)
    record_admin_action(
        session, actor_id=admin_id, action_type="subscription_plan_updated",
        resource_type="subscription_plan", resource_id=row.id, summary="Abonelik paketi güncellendi.",
        details={"changed_fields": sorted(changes), "is_active": row.is_active}, request_id=request_id,
    )
    session.flush()
    session.refresh(row)
    result = PlanRead.model_validate(row)
    session.commit()
    return result
