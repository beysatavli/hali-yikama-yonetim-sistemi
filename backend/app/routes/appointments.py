from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session

from app.auth.dependencies import get_current_user_id
from app.database import get_db
from app.routes.appointment_errors import appointment_errors
from app.schemas.appointment import (
    AppointmentCreate, AppointmentRead, AppointmentReschedule, AppointmentStatus,
    AppointmentStatusUpdate,
)
from app.services.appointment_service import AppointmentService


router = APIRouter(prefix="/api/appointments", tags=["Appointments"])


@router.post("/", response_model=AppointmentRead, status_code=201)
def create_appointment(
    data: AppointmentCreate,
    user_id: int = Depends(get_current_user_id),
    session: Session = Depends(get_db),
):
    with appointment_errors(session):
        return AppointmentService.create_appointment(session, user_id, data.model_dump())


@router.get("/order/{order_id}", response_model=list[AppointmentRead])
def list_order_appointments(
    order_id: int,
    offset: int = Query(default=0, ge=0),
    limit: int = Query(default=100, ge=1, le=200),
    user_id: int = Depends(get_current_user_id),
    session: Session = Depends(get_db),
):
    with appointment_errors(session):
        return AppointmentService.list_order_appointments(session, user_id, order_id, offset=offset, limit=limit)


@router.get("/vendor/{vendor_id}", response_model=list[AppointmentRead])
def list_vendor_appointments(
    vendor_id: int,
    status: AppointmentStatus | None = None,
    offset: int = Query(default=0, ge=0),
    limit: int = Query(default=100, ge=1, le=200),
    user_id: int = Depends(get_current_user_id),
    session: Session = Depends(get_db),
):
    with appointment_errors(session):
        return AppointmentService.list_vendor_appointments(session, user_id, vendor_id, status=status, offset=offset, limit=limit)


@router.get("/{appointment_id}", response_model=AppointmentRead)
def get_appointment(
    appointment_id: int,
    user_id: int = Depends(get_current_user_id),
    session: Session = Depends(get_db),
):
    with appointment_errors(session):
        return AppointmentService.get_appointment(session, user_id, appointment_id)


@router.patch("/{appointment_id}/status", response_model=AppointmentRead)
def update_appointment_status(
    appointment_id: int,
    data: AppointmentStatusUpdate,
    user_id: int = Depends(get_current_user_id),
    session: Session = Depends(get_db),
):
    with appointment_errors(session):
        return AppointmentService.update_status(session, user_id, appointment_id, data.status)


@router.post("/{appointment_id}/reschedule", response_model=AppointmentRead, status_code=201)
def reschedule_appointment(
    appointment_id: int,
    data: AppointmentReschedule,
    user_id: int = Depends(get_current_user_id),
    session: Session = Depends(get_db),
):
    with appointment_errors(session):
        return AppointmentService.reschedule(session, user_id, appointment_id, data.model_dump(exclude_unset=True))
