from fastapi import APIRouter, HTTPException
from sqlalchemy.orm import Session

from app.database import engine
from app.schemas.stain import StainCreate
from app.services.stain_service import StainService


router = APIRouter(
    prefix="/api/stains",
    tags=["Stains"]
)


@router.get("/carpet/{carpet_id}")
def get_carpet_stains(carpet_id: int):
    with Session(engine) as session:
        stains = StainService.get_stains_by_carpet(
            session,
            carpet_id
        )

        return [
            {
                "id": stain.id,
                "carpet_id": stain.carpet_id,
                "stain_type": stain.stain_type,
                "region": stain.region,
                "quantity": stain.quantity,
                "photo_url": stain.photo_url,
                "description": stain.description,
            }
            for stain in stains
        ]


@router.get("/{stain_id}")
def get_stain(stain_id: int):
    with Session(engine) as session:
        stain = StainService.get_stain_by_id(
            session,
            stain_id
        )

        if not stain:
            raise HTTPException(
                status_code=404,
                detail="Leke bulunamadı."
            )

        return {
            "id": stain.id,
            "carpet_id": stain.carpet_id,
            "stain_type": stain.stain_type,
            "region": stain.region,
            "quantity": stain.quantity,
            "photo_url": stain.photo_url,
            "description": stain.description,
        }


@router.post("/")
def create_stain(stain_data: StainCreate):
    with Session(engine) as session:
        stain = StainService.create_stain(
            session,
            stain_data
        )

        return {
            "id": stain.id,
            "carpet_id": stain.carpet_id,
            "stain_type": stain.stain_type,
            "region": stain.region,
            "quantity": stain.quantity,
            "photo_url": stain.photo_url,
            "description": stain.description,
        }