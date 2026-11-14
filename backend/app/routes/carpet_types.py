from fastapi import APIRouter, Depends
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.database import get_db
from app.models.carpet_type import CarpetType


router = APIRouter(prefix="/api/carpet-types", tags=["Carpet Types"])


@router.get("/")
def list_carpet_types(session: Session = Depends(get_db)):
    types = session.scalars(
        select(CarpetType)
        .where(CarpetType.is_active.is_(True))
        .order_by(CarpetType.name)
    ).all()
    return [
        {"id": item.id, "code": item.code, "name": item.name, "description": item.description}
        for item in types
    ]
