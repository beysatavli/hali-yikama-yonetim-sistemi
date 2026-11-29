from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, Path, Query, Response
from sqlalchemy.orm import Session

from app.auth.admin import active_admin
from app.database import get_db
from app.models.admin_audit_log import AdminAuditLog
from app.routes.private_uploads import PRIVATE_HEADERS
from app.schemas.admin_audit_log import AdminAuditLogPage, AdminAuditLogQuery, AdminAuditLogRead
from app.services.admin_audit_service import list_admin_audit_logs


router = APIRouter(
    prefix="/api/admin/audit-logs", tags=["Yönetici İşlem Geçmişi"], dependencies=[Depends(active_admin)],
)
Db = Annotated[Session, Depends(get_db)]


@router.get("", response_model=AdminAuditLogPage)
def audit_logs(response: Response, db: Db, query: Annotated[AdminAuditLogQuery, Query()]):
    response.headers.update(PRIVATE_HEADERS)
    return list_admin_audit_logs(db, query)


@router.get("/{log_id}", response_model=AdminAuditLogRead)
def audit_log_detail(response: Response, db: Db, log_id: Annotated[int, Path(gt=0, le=2**63 - 1)]):
    row = db.get(AdminAuditLog, log_id)
    if row is None:
        raise HTTPException(404, detail="Yönetici işlem kaydı bulunamadı.", headers=PRIVATE_HEADERS)
    response.headers.update(PRIVATE_HEADERS)
    return row
