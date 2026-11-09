from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from app.auth.dependencies import require_role
from app.database import get_db
from app.models.carpet_inspection import CarpetInspection
from app.schemas.inspection import InspectionCreate
from app.services.inspection_service import InspectionService


router = APIRouter(prefix="/api/inspections", tags=["Inspections"])


def serialize_inspection(inspection: CarpetInspection):
    return {
        "id": inspection.id,
        "order_item_id": inspection.order_item_id,
        "inspected_by": inspection.inspected_by,
        "version_number": inspection.version_number,
        "carpet_type_id": inspection.carpet_type_id,
        "length_m": float(inspection.length_m),
        "width_m": float(inspection.width_m),
        "sqm": float(inspection.sqm) if inspection.sqm is not None else None,
        "has_stains": inspection.has_stains,
        "condition_description": inspection.condition_description,
        "inspection_note": inspection.inspection_note,
        "inspected_at": inspection.inspected_at.isoformat() if inspection.inspected_at else None,
    }


@router.post("/order-item/{order_item_id}", status_code=201)
def create_inspection(
    order_item_id: int,
    data: InspectionCreate,
    user: dict = Depends(require_role("vendor_owner")),
    session: Session = Depends(get_db),
):
    try:
        inspection = InspectionService.create_inspection(
            session, order_item_id, user["user_id"], data.model_dump()
        )
        return serialize_inspection(inspection)
    except LookupError as error:
        session.rollback()
        raise HTTPException(status_code=404, detail=str(error))
    except PermissionError as error:
        session.rollback()
        raise HTTPException(status_code=403, detail=str(error))
    except ValueError as error:
        session.rollback()
        raise HTTPException(status_code=409, detail=str(error))
    except Exception:
        session.rollback()
        raise HTTPException(status_code=409, detail="Fiziksel kontrol veritabanı kurallarına uymuyor.")


@router.get("/order-item/{order_item_id}")
def list_inspections(
    order_item_id: int,
    user: dict = Depends(require_role("vendor_owner")),
    session: Session = Depends(get_db),
):
    try:
        inspections = InspectionService.get_order_item_inspections(
            session, order_item_id, user["user_id"]
        )
        return [serialize_inspection(item) for item in inspections]
    except LookupError as error:
        raise HTTPException(status_code=404, detail=str(error))
