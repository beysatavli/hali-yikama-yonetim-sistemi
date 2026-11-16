from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.database import get_db
from app.models.location import City, District


router = APIRouter(prefix="/api/locations", tags=["Locations"])


@router.get("/cities")
def list_cities(q: str | None = Query(None, max_length=100), offset: int = Query(0, ge=0),
                limit: int = Query(100, ge=1, le=200), session: Session = Depends(get_db)):
    query = select(City)
    if q and q.strip():
        query = query.where(City.name.icontains(q.strip(), autoescape=True))
    cities = session.scalars(query.order_by(City.name, City.id).offset(offset).limit(limit))
    return [{"id": city.id, "plate_code": city.plate_code, "name": city.name} for city in cities]


@router.get("/cities/{city_id}/districts")
def list_districts(city_id: int, offset: int = Query(0, ge=0), limit: int = Query(100, ge=1, le=200),
                   session: Session = Depends(get_db)):
    if session.get(City, city_id) is None:
        raise HTTPException(status_code=404, detail="İl bulunamadı.")
    districts = session.scalars(select(District).where(District.city_id == city_id).order_by(
        District.name, District.id,
    ).offset(offset).limit(limit))
    return [{"id": district.id, "city_id": district.city_id, "name": district.name} for district in districts]
