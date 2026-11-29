from uuid import UUID

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models.admin_audit_log import AdminAuditLog
from app.schemas.admin_audit_log import AdminAuditLogPage, AdminAuditLogQuery


def record_admin_action(
    session: Session, *, actor_id: int, action_type: str, resource_type: str, resource_id: int,
    summary: str, details: dict, request_id: UUID | None = None,
) -> None:
    # The caller commits the mutation and its audit record together.
    session.add(AdminAuditLog(
        actor_user_id=actor_id, action_type=action_type, resource_type=resource_type,
        resource_id=resource_id, summary=summary, details=details, request_id=request_id,
    ))


def list_admin_audit_logs(session: Session, query: AdminAuditLogQuery) -> AdminAuditLogPage:
    equality_filters = query.model_dump(exclude_none=True, exclude={
        "limit", "offset", "occurred_from", "occurred_before",
    })
    statement = select(AdminAuditLog).filter_by(**equality_filters)
    if query.occurred_from is not None:
        statement = statement.where(AdminAuditLog.occurred_at >= query.occurred_from)
    if query.occurred_before is not None:
        statement = statement.where(AdminAuditLog.occurred_at < query.occurred_before)
    statement = statement.order_by(
        AdminAuditLog.occurred_at.desc(), AdminAuditLog.id.desc(),
    ).offset(query.offset).limit(query.limit + 1)
    rows = session.scalars(statement).all()
    return AdminAuditLogPage(items=rows[:query.limit], has_more=len(rows) > query.limit)
