from typing import Annotated

from fastapi import APIRouter, Depends, Path, Response
from sqlalchemy.orm import Session

from app.auth.dependencies import get_current_user_id, require_role
from app.database import get_db
from app.routes.transport_tasks import transport_errors
from app.schemas.delivery_confirmation import DeliveryConfirmationCreate, DeliveryConfirmationRead, DeliveryQRRead
from app.services.delivery_confirmation_service import confirm_delivery, issue_delivery_qr, list_delivery_confirmations


router = APIRouter(prefix="/api", tags=["Delivery Confirmations"])
ResourceId = Annotated[int, Path(gt=0, le=2**63 - 1)]
Customer = Annotated[dict, Depends(require_role("customer"))]
Courier = Annotated[dict, Depends(require_role("courier"))]
UserId = Annotated[int, Depends(get_current_user_id)]
Db = Annotated[Session, Depends(get_db)]


@router.post("/order-items/{order_item_id}/delivery-qr", response_model=DeliveryQRRead)
def create_proof(order_item_id: ResourceId, response: Response, user: Customer, session: Db):
    with transport_errors(session):
        result = issue_delivery_qr(session, user["user_id"], order_item_id)
    response.headers["Cache-Control"] = "private, no-store"
    return result


@router.post("/transport-tasks/{task_id}/delivery-confirmations", response_model=DeliveryConfirmationRead,
             status_code=201, responses={200: {"model": DeliveryConfirmationRead}})
def create_confirmation(task_id: ResourceId, data: DeliveryConfirmationCreate, response: Response,
                        user: Courier, session: Db):
    with transport_errors(session):
        result, created = confirm_delivery(session, user["user_id"], task_id, data.qr_payload)
    if not created:
        response.status_code = 200
    response.headers["Cache-Control"] = "private, no-store"
    return result


@router.get("/transport-tasks/{task_id}/delivery-confirmations", response_model=list[DeliveryConfirmationRead])
def read_confirmations(task_id: ResourceId, response: Response, user_id: UserId, session: Db):
    with transport_errors(session):
        result = list_delivery_confirmations(session, user_id, task_id)
    response.headers["Cache-Control"] = "private, no-store"
    return result
