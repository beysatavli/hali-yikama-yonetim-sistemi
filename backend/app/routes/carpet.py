from fastapi import APIRouter
from sqlalchemy.orm import Session

from app.database import engine
from app.schemas.carpet import CarpetCreate
from app.services.carpet_service import CarpetService


router = APIRouter(
    prefix="/api/carpets",
    tags=["Carpets"]
)


@router.get("/customer/{customer_id}")
def get_customer_carpets(customer_id: int):
    with Session(engine) as session:
        carpets = CarpetService.get_customer_carpets(
            session,
            customer_id
        )

        return [
            {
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
            for carpet in carpets
        ]


@router.get("/{carpet_id}")
def get_carpet(carpet_id: int):
    with Session(engine) as session:
        carpet = CarpetService.get_carpet_by_id(
            session,
            carpet_id
        )

        if not carpet:
            return {"message": "Halı bulunamadı."}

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


@router.post("/")
def create_carpet(carpet_data: CarpetCreate):
    with Session(engine) as session:
        carpet = CarpetService.create_carpet(
            session,
            carpet_data
        )

@router.put("/{carpet_id}")
def update_carpet(
    carpet_id: int,
    carpet_data: CarpetCreate
):
    with Session(engine) as session:
        carpet = CarpetService.update_carpet(
            session,
            carpet_id,
            carpet_data
        )

        if not carpet:
            return {"message": "Halı bulunamadı."}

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