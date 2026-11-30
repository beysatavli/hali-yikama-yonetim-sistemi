from string import Template as MessageTemplate
from uuid import UUID

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models.notification_template import NotificationTemplate
from app.schemas.notification_template import (
    TemplateCreate, TemplatePage, TemplatePreview, TemplateQuery, TemplateRead,
)
from app.services.admin_audit_service import record_admin_action


def list_templates(session: Session, query: TemplateQuery) -> TemplatePage:
    filters = query.model_dump(exclude_none=True, exclude={"offset", "limit"})
    statement = select(NotificationTemplate).filter_by(**filters).order_by(
        NotificationTemplate.updated_at.desc(), NotificationTemplate.id.desc(),
    ).offset(query.offset).limit(query.limit + 1)
    rows = session.scalars(statement).all()
    return TemplatePage(items=rows[:query.limit], has_more=len(rows) > query.limit)


def get_template(session: Session, template_id: int, *, lock: bool = False) -> NotificationTemplate:
    row = session.get(NotificationTemplate, template_id, with_for_update=lock)
    if row is None:
        raise LookupError("Bildirim şablonu bulunamadı.")
    return row


def create_template(session: Session, data: TemplateCreate, admin_id: int, request_id: UUID) -> TemplateRead:
    row = NotificationTemplate(**data.model_dump())
    session.add(row)
    session.flush()
    record_admin_action(
        session, actor_id=admin_id, action_type="notification_template_created",
        resource_type="notification_template", resource_id=row.id, summary="Bildirim şablonu oluşturuldu.",
        details={"channel": row.channel, "notification_type": row.notification_type, "is_active": row.is_active},
        request_id=request_id,
    )
    result = TemplateRead.model_validate(row)
    session.commit()
    return result


def update_template(
    session: Session, template_id: int, values: dict, admin_id: int, request_id: UUID,
) -> TemplateRead:
    row = get_template(session, template_id, lock=True)
    changes = {name: value for name, value in values.items() if getattr(row, name) != value}
    if not changes:
        return TemplateRead.model_validate(row)
    for name, value in changes.items():
        setattr(row, name, value)

    record_admin_action(
        session, actor_id=admin_id, action_type="notification_template_updated",
        resource_type="notification_template", resource_id=row.id, summary="Bildirim şablonu güncellendi.",
        details={"changed_fields": sorted(changes), "is_active": row.is_active}, request_id=request_id,
    )
    session.flush()
    session.refresh(row)
    result = TemplateRead.model_validate(row)
    session.commit()
    return result


def preview_template(row: NotificationTemplate, variables: dict[str, str]) -> TemplatePreview:
    return render_message(row.title_template, row.body_template, variables)


def render_message(title_template: str | None, body_template: str, variables: dict[str, str]) -> TemplatePreview:
    title = MessageTemplate(title_template) if title_template is not None else None
    body = MessageTemplate(body_template)
    fields = (body,) if title is None else (title, body)
    for field in fields:
        if not field.is_valid():
            raise ValueError("Şablonun değişken sözdizimi geçersiz.")
    missing = sorted({name for field in fields for name in field.get_identifiers()} - variables.keys())
    if missing:
        raise ValueError(f"Eksik değişkenler: {', '.join(missing)}")

    output_size = sum(len(field.template) for field in fields)
    for field in fields:
        for match in field.pattern.finditer(field.template):
            name = match["named"] or match["braced"]
            output_size += (len(variables[name]) if name else 1) - len(match[0])
    if output_size > 64000:
        raise ValueError("Önizleme 64.000 karakteri aşamaz.")
    return TemplatePreview(title=title.substitute(variables) if title is not None else None,
                           body=body.substitute(variables))
