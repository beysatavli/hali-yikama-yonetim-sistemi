from datetime import datetime
from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, Query, Response
from sqlalchemy.orm import Session

from app.auth.admin import active_admin
from app.database import get_db
from app.models.location import District
from app.models.vendor import Vendor
from app.schemas.admin_report import AdminReport, ReportPeriod
from app.schemas.demand_forecast import DemandForecast, DemandForecastMode
from app.services.admin_report_service import REPORT_TIMEZONE, get_admin_report
from app.services.demand_forecast_service import forecast_demand


router = APIRouter(prefix="/api/admin/reports", tags=["Admin Reports"], dependencies=[Depends(active_admin)])


@router.get("", response_model=AdminReport)
def reports(
    response: Response,
    session: Annotated[Session, Depends(get_db)],
    period: ReportPeriod = "monthly",
):
    response.headers["Cache-Control"] = "no-store"
    return get_admin_report(session, today=datetime.now(REPORT_TIMEZONE).date(), period=period)


@router.get("/demand-forecast", response_model=DemandForecast)
def demand_forecast(
    response: Response,
    session: Annotated[Session, Depends(get_db)],
    days: Annotated[int, Query(ge=1, le=14)] = 7,
    vendor_id: Annotated[int | None, Query(gt=0, le=2**63 - 1)] = None,
    district_id: Annotated[int | None, Query(gt=0, le=2**63 - 1)] = None,
    mode: DemandForecastMode = "recent",
):
    response.headers["Cache-Control"] = "no-store"
    if vendor_id is not None and session.get(Vendor, vendor_id) is None:
        raise HTTPException(404, detail="Firma bulunamadı.")
    district = session.get(District, district_id) if district_id is not None else None
    if district_id is not None and district is None:
        raise HTTPException(404, detail="İlçe bulunamadı.")
    return forecast_demand(
        session, datetime.now(REPORT_TIMEZONE).date(), days, vendor_id, district=district, mode=mode,
    )
