from datetime import datetime
from typing import Annotated

from fastapi import APIRouter, Depends, Response
from sqlalchemy.orm import Session

from app.auth.admin import active_admin
from app.database import get_db
from app.schemas.admin_report import AdminReport, ReportPeriod
from app.services.admin_report_service import REPORT_TIMEZONE, get_admin_report


router = APIRouter(prefix="/api/admin/reports", tags=["Admin Reports"], dependencies=[Depends(active_admin)])


@router.get("", response_model=AdminReport)
def reports(
    response: Response,
    session: Annotated[Session, Depends(get_db)],
    period: ReportPeriod = "monthly",
):
    response.headers["Cache-Control"] = "no-store"
    return get_admin_report(session, today=datetime.now(REPORT_TIMEZONE).date(), period=period)
