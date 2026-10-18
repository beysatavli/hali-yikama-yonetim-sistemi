from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from app.auth.dependencies import require_role
from app.auth.ownership import get_owned_carpet_or_404
from app.database import get_db
from app.schemas.stain import StainCreate
from app.services.carpet_service import CarpetService
from app.services.stain_service import StainService


router = APIRouter(
    prefix="/api/stains",
    tags=["Stains"]
)


def serialize_stain(stain):
    return {
        "id": stain.id,
        "carpet_id": stain.carpet_id,
        "stain_type": stain.stain_type,
        "region": stain.region,
        "quantity": stain.quantity,
        "photo_url": stain.photo_url,
        "description": stain.description,
    }


# Tüm leke işlemleri müşteriye özeldir ve yalnızca müşterinin KENDİ halıları
# üzerinde yapılabilir (başkasının halısı için 404 döner).


@router.get("/carpet/{carpet_id}")
def get_carpet_stains(
    carpet_id: int,
    user: dict = Depends(require_role("customer")),
    session: Session = Depends(get_db),
):
    get_owned_carpet_or_404(session, carpet_id, user["user_id"])

    stains = StainService.get_stains_by_carpet(
        session,
        carpet_id
    )

    return [serialize_stain(stain) for stain in stains]


@router.get("/{stain_id}")
def get_stain(
    stain_id: int,
    user: dict = Depends(require_role("customer")),
    session: Session = Depends(get_db),
):
    stain = StainService.get_stain_by_id(
        session,
        stain_id
    )

    # Leke yoksa da, lekenin halısı başkasınaysa da aynı cevap verilir.
    if not stain or CarpetService.get_carpet_by_id(
        session,
        stain.carpet_id,
        user["user_id"],
    ) is None:
        raise HTTPException(
            status_code=404,
            detail="Leke bulunamadı."
        )

    return serialize_stain(stain)


@router.post("/")
def create_stain(
    stain_data: StainCreate,
    user: dict = Depends(require_role("customer")),
    session: Session = Depends(get_db),
):
    get_owned_carpet_or_404(session, stain_data.carpet_id, user["user_id"])

    stain = StainService.create_stain(
        session,
        stain_data
    )

    return serialize_stain(stain)
