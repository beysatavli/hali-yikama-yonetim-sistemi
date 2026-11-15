from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session

from app.auth.dependencies import get_current_user_id
from app.database import get_db
from app.routes.appointment_errors import appointment_errors
from app.schemas.appointment import AppointmentType, TimeSlotAvailability, TimeSlotCreate, TimeSlotRead, TimeSlotUpdate
from app.services.time_slot_service import TimeSlotService


router = APIRouter(prefix="/api/vendor-time-slots", tags=["Vendor Time Slots"])


@router.get("/vendor/{vendor_id}", response_model=list[TimeSlotAvailability])
def list_slots(
    vendor_id: int,
    slot_type: AppointmentType | None = None,
    include_unavailable: bool = False,
    offset: int = Query(default=0, ge=0),
    limit: int = Query(default=100, ge=1, le=200),
    user_id: int = Depends(get_current_user_id),
    session: Session = Depends(get_db),
):
    with appointment_errors(session):
        return TimeSlotService.list_slots(session, user_id, vendor_id, slot_type=slot_type,
                                          include_unavailable=include_unavailable, offset=offset, limit=limit)


@router.post("/vendor/{vendor_id}", response_model=TimeSlotRead, status_code=201)
def create_slot(
    vendor_id: int,
    data: TimeSlotCreate,
    user_id: int = Depends(get_current_user_id),
    session: Session = Depends(get_db),
):
    with appointment_errors(session):
        return TimeSlotService.create_slot(session, user_id, vendor_id, data.model_dump())


@router.patch("/{slot_id}", response_model=TimeSlotRead)
def update_slot(
    slot_id: int,
    data: TimeSlotUpdate,
    user_id: int = Depends(get_current_user_id),
    session: Session = Depends(get_db),
):
    with appointment_errors(session):
        return TimeSlotService.update_slot(session, user_id, slot_id, data.model_dump(exclude_unset=True))
