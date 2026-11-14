from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session

from app.auth.dependencies import get_current_user_id
from app.database import get_db
from app.routes.vendor_resource_errors import vendor_resource_errors
from app.schemas.vendor_resources import StaffCreate, StaffRead, StaffRoleCreate, StaffRoleRead, StaffStatusUpdate
from app.services.vendor_staff_service import VendorStaffService


router = APIRouter(prefix="/api/vendor-staff", tags=["Vendor Staff"])


@router.get("/me", response_model=list[StaffRead])
def own_memberships(offset: int = Query(0, ge=0), limit: int = Query(100, ge=1, le=200),
                    user_id: int = Depends(get_current_user_id), session: Session = Depends(get_db)):
    with vendor_resource_errors(session):
        return VendorStaffService.own_memberships(session, user_id, offset=offset, limit=limit)


@router.get("/vendor/{vendor_id}", response_model=list[StaffRead])
def list_members(vendor_id: int, active_only: bool = False, offset: int = Query(0, ge=0),
                 limit: int = Query(100, ge=1, le=200), user_id: int = Depends(get_current_user_id),
                 session: Session = Depends(get_db)):
    with vendor_resource_errors(session):
        return VendorStaffService.list_members(session, user_id, vendor_id, active_only=active_only, offset=offset, limit=limit)


@router.post("/vendor/{vendor_id}", response_model=StaffRead, status_code=201)
def add_member(vendor_id: int, data: StaffCreate, user_id: int = Depends(get_current_user_id), session: Session = Depends(get_db)):
    with vendor_resource_errors(session):
        return VendorStaffService.add_member(session, user_id, vendor_id, data.model_dump())


@router.get("/{staff_id}", response_model=StaffRead)
def get_member(staff_id: int, user_id: int = Depends(get_current_user_id), session: Session = Depends(get_db)):
    with vendor_resource_errors(session):
        return VendorStaffService.get_member(session, user_id, staff_id)


@router.patch("/{staff_id}/status", response_model=StaffRead)
def update_status(staff_id: int, data: StaffStatusUpdate, user_id: int = Depends(get_current_user_id), session: Session = Depends(get_db)):
    with vendor_resource_errors(session):
        return VendorStaffService.update_status(session, user_id, staff_id, data.status)


@router.post("/{staff_id}/roles", response_model=StaffRoleRead, status_code=201)
def assign_role(staff_id: int, data: StaffRoleCreate, user_id: int = Depends(get_current_user_id), session: Session = Depends(get_db)):
    with vendor_resource_errors(session):
        return VendorStaffService.assign_role(session, user_id, staff_id, data.role_code)


@router.patch("/{staff_id}/roles/{role_id}/revoke", response_model=StaffRoleRead)
def revoke_role(staff_id: int, role_id: int, user_id: int = Depends(get_current_user_id), session: Session = Depends(get_db)):
    with vendor_resource_errors(session):
        return VendorStaffService.revoke_role(session, user_id, staff_id, role_id)
