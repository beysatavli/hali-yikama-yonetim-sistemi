from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from app.auth.dependencies import require_role
from app.database import get_db
from app.models.carpet_stain import CarpetStain
from app.models.order_item import OrderItem
from app.schemas.stain import StainCreate
from app.services.stain_service import StainService


router = APIRouter(prefix="/api/stains", tags=["Stains"])


def serialize_stain(stain: CarpetStain):
    return {
        "id": stain.id,
        "order_item_id": stain.order_item_id,
        "stain_type_id": stain.stain_type_id,
        "reported_by": stain.reported_by,
        "source": stain.source,
        "inspection_id": stain.inspection_id,
        "supersedes_id": stain.supersedes_id,
        "custom_type_name": stain.custom_type_name,
        "quantity": stain.quantity,
        "severity": stain.severity,
        "position_description": stain.position_description,
        "age_description": stain.age_description,
        "previous_treatment": stain.previous_treatment,
        "description": stain.description,
        "created_at": stain.created_at.isoformat() if stain.created_at else None,
    }


def get_owned_order_item(session: Session, order_item_id: int, customer_id: int):
    item = session.get(OrderItem, order_item_id)
    if item is None or item.customer_id != customer_id:
        raise HTTPException(status_code=404, detail="Sipariş halısı bulunamadı.")
    return item


@router.get("/order-item/{order_item_id}")
def get_order_item_stains(
    order_item_id: int,
    user: dict = Depends(require_role("customer")),
    session: Session = Depends(get_db),
):
    get_owned_order_item(session, order_item_id, user["user_id"])
    stains = StainService.get_stains_by_order_item(session, order_item_id)
    return [serialize_stain(stain) for stain in stains]


@router.post("/order-item/{order_item_id}", status_code=201)
def create_order_item_stain(
    order_item_id: int,
    stain_data: StainCreate,
    user: dict = Depends(require_role("customer")),
    session: Session = Depends(get_db),
):
    get_owned_order_item(session, order_item_id, user["user_id"])
    try:
        stain = StainService.create_customer_stain(
            session, order_item_id, user["user_id"], stain_data.model_dump()
        )
        return serialize_stain(stain)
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
        raise HTTPException(status_code=422, detail="Leke kaydı veritabanı kurallarına uymuyor.")


@router.get("/{stain_id}")
def get_stain(
    stain_id: int,
    user: dict = Depends(require_role("customer")),
    session: Session = Depends(get_db),
):
    stain = StainService.get_stain_by_id(session, stain_id)
    item = session.get(OrderItem, stain.order_item_id) if stain else None
    if item is None or item.customer_id != user["user_id"]:
        raise HTTPException(status_code=404, detail="Leke kaydı bulunamadı.")
    return serialize_stain(stain)
