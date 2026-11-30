from typing import Annotated

from fastapi import APIRouter, Depends, Path, Query, Response
from sqlalchemy.orm import Session

from app.auth.dependencies import require_role
from app.database import get_db
from app.routes.vendor_resource_errors import vendor_resource_errors
from app.schemas.quality_control import QualityCheckCreate, QualityCheckPage, QualityCheckRead
from app.services.quality_control_service import list_quality_checks, record_quality_check


router = APIRouter(prefix="/api/order-items", tags=["Quality Control"])
OrderItemId = Annotated[int, Path(gt=0, le=2**63 - 1)]
VendorUser = Annotated[dict, Depends(require_role("vendor_staff"))]
Db = Annotated[Session, Depends(get_db)]


@router.post("/{order_item_id}/quality-checks", response_model=QualityCheckRead, status_code=201)
def create_quality_check(order_item_id: OrderItemId, data: QualityCheckCreate, response: Response,
                         user: VendorUser, session: Db):
    with vendor_resource_errors(session):
        result = record_quality_check(session, user["user_id"], order_item_id, data)
    response.headers["Cache-Control"] = "private, no-store"
    return result


@router.get("/{order_item_id}/quality-checks", response_model=QualityCheckPage)
def read_quality_checks(order_item_id: OrderItemId, response: Response, user: VendorUser, session: Db,
                        offset: Annotated[int, Query(ge=0, le=2**63 - 1)] = 0,
                        limit: Annotated[int, Query(ge=1, le=100)] = 25):
    with vendor_resource_errors(session):
        result = list_quality_checks(session, user["user_id"], order_item_id, offset=offset, limit=limit)
    response.headers["Cache-Control"] = "private, no-store"
    return result
