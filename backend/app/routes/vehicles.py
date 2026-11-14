from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session

from app.auth.dependencies import get_current_user_id
from app.database import get_db
from app.routes.vendor_resource_errors import vendor_resource_errors
from app.schemas.vendor_resources import VehicleCreate, VehicleRead, VehicleUpdate
from app.services.vehicle_service import VehicleService


router = APIRouter(prefix="/api/vehicles", tags=["Vehicles"])


@router.get("/vendor/{vendor_id}", response_model=list[VehicleRead])
def list_vehicles(vendor_id: int, active_only: bool = False, include_archived: bool = False,
                  offset: int = Query(0, ge=0), limit: int = Query(100, ge=1, le=200),
                  user_id: int = Depends(get_current_user_id), session: Session = Depends(get_db)):
    with vendor_resource_errors(session):
        return VehicleService.list_vehicles(session, user_id, vendor_id, active_only=active_only,
                                            include_archived=include_archived, offset=offset, limit=limit)


@router.post("/vendor/{vendor_id}", response_model=VehicleRead, status_code=201)
def create_vehicle(vendor_id: int, data: VehicleCreate, user_id: int = Depends(get_current_user_id), session: Session = Depends(get_db)):
    with vendor_resource_errors(session):
        return VehicleService.create_vehicle(session, user_id, vendor_id, data.model_dump())


@router.get("/{vehicle_id}", response_model=VehicleRead)
def get_vehicle(vehicle_id: int, user_id: int = Depends(get_current_user_id), session: Session = Depends(get_db)):
    with vendor_resource_errors(session):
        return VehicleService.get_vehicle(session, user_id, vehicle_id)


@router.patch("/{vehicle_id}", response_model=VehicleRead)
def update_vehicle(vehicle_id: int, data: VehicleUpdate, user_id: int = Depends(get_current_user_id), session: Session = Depends(get_db)):
    with vendor_resource_errors(session):
        return VehicleService.update_vehicle(session, user_id, vehicle_id, data.model_dump(exclude_unset=True))


@router.delete("/{vehicle_id}", response_model=VehicleRead)
def archive_vehicle(vehicle_id: int, user_id: int = Depends(get_current_user_id), session: Session = Depends(get_db)):
    with vendor_resource_errors(session):
        return VehicleService.archive_vehicle(session, user_id, vehicle_id)
