from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from app.auth.dependencies import require_role
from app.database import get_db
from app.schemas.carpet import CarpetCreate
from app.services.carpet_service import CarpetService


router = APIRouter(
    prefix="/api/carpets",
    tags=["Carpets"],
)


def serialize_carpet(carpet):
    return {
        "id": carpet.id,
        "customer_id": carpet.customer_id,
        "photo_url": carpet.photo_url,
        "fabric_type": carpet.fabric_type,
        "length_m": float(carpet.length_m) if carpet.length_m is not None else None,
        "width_m": float(carpet.width_m) if carpet.width_m is not None else None,
        "sqm": float(carpet.sqm) if carpet.sqm is not None else None,
        "quantity": carpet.quantity,
        "color": carpet.color,
        "stain_description": carpet.stain_description,
        "condition_description": carpet.condition_description,
        "description": carpet.description,
        "is_user_overridden": carpet.is_user_overridden,
    }


@router.get("/customer/{customer_id}")
def get_customer_carpets(
    customer_id: int,
    user: dict = Depends(require_role("customer")),
    session: Session = Depends(get_db),
):
    if customer_id != user["user_id"]:
        raise HTTPException(status_code=404, detail="Halılar bulunamadı.")

    carpets = CarpetService.get_customer_carpets(session, customer_id)
    return [serialize_carpet(carpet) for carpet in carpets]


@router.get("/{carpet_id}")
def get_carpet(
    carpet_id: int,
    user: dict = Depends(require_role("customer")),
    session: Session = Depends(get_db),
):
    carpet = CarpetService.get_carpet_by_id(
        session,
        carpet_id,
        user["user_id"],
    )

    if carpet is None:
        raise HTTPException(status_code=404, detail="Halı bulunamadı.")

    return serialize_carpet(carpet)


@router.post("/", status_code=201)
def create_carpet(
    carpet_data: CarpetCreate,
    user: dict = Depends(require_role("customer")),
    session: Session = Depends(get_db),
):
    carpet = CarpetService.create_carpet(
        session,
        user["user_id"],
        carpet_data,
    )
    return serialize_carpet(carpet)


@router.put("/{carpet_id}")
def update_carpet(
    carpet_id: int,
    carpet_data: CarpetCreate,
    user: dict = Depends(require_role("customer")),
    session: Session = Depends(get_db),
):
    carpet = CarpetService.update_carpet(
        session,
        carpet_id,
        user["user_id"],
        carpet_data,
    )

    if carpet is None:
        raise HTTPException(status_code=404, detail="Halı bulunamadı.")

    return serialize_carpet(carpet)
