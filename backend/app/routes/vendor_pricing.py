from fastapi import APIRouter, Depends, HTTPException, Response
from sqlalchemy.orm import Session
from app.auth.dependencies import require_role
from app.auth.ownership import get_active_vendor_id_for_user
from app.database import get_db
from app.models.vendor_service_area import City
from app.repositories.vendor_pricing_repository import MODELS, VendorPricingRepository
from app.schemas.vendor_pricing import PriceCreate, PriceUpdate, PricingKind
from app.services.vendor_pricing_service import PricingConflict, VendorPricingService

router = APIRouter(prefix='/api/vendor-pricing', tags=['Vendor Pricing'])


def authorize(session, user, vendor_id):
    get_active_vendor_id_for_user(session, user['user_id'], vendor_id=vendor_id)


def owned_price(session, user, vendor_id, kind, price_id):
    authorize(session, user, vendor_id)
    price = VendorPricingRepository.get(session, kind, price_id)
    if price is None or price.vendor_id != vendor_id:
        raise HTTPException(404, 'Fiyat kaydı bulunamadı.')
    return price


def serialize(session, price, kind):
    item = session.get(MODELS[kind][1], getattr(price, MODELS[kind][2]))
    name = item.name
    if kind == 'areas':
        name = f'{session.get(City, item.city_id).name} / {name}'
    return VendorPricingService.serialize(price, kind, name)


@router.get('/{vendor_id}/{kind}/catalog')
def catalog(vendor_id: int, kind: PricingKind, user: dict = Depends(require_role('vendor')), session: Session = Depends(get_db)):
    authorize(session, user, vendor_id)
    rows = VendorPricingRepository.catalog(session, kind)
    if kind == 'areas':
        return [{'id': district.id, 'name': f'{city} / {district.name}'} for district, city in rows]
    return [{'id': item.id, 'name': item.name} for item in rows]


@router.get('/{vendor_id}/{kind}')
def list_prices(vendor_id: int, kind: PricingKind, user: dict = Depends(require_role('vendor')), session: Session = Depends(get_db)):
    authorize(session, user, vendor_id)
    return [serialize(session, price, kind) for price, _ in VendorPricingRepository.list_prices(session, vendor_id, kind)]


@router.post('/{vendor_id}/{kind}', status_code=201)
def create_price(vendor_id: int, kind: PricingKind, data: PriceCreate, user: dict = Depends(require_role('vendor')), session: Session = Depends(get_db)):
    authorize(session, user, vendor_id)
    try:
        return serialize(session, VendorPricingService.create(session, vendor_id, kind, data.model_dump()), kind)
    except LookupError as error:
        raise HTTPException(404, str(error)) from error
    except PricingConflict as error:
        raise HTTPException(409, str(error)) from error


@router.patch('/{vendor_id}/{kind}/{price_id}')
def update_price(vendor_id: int, kind: PricingKind, price_id: int, data: PriceUpdate, user: dict = Depends(require_role('vendor')), session: Session = Depends(get_db)):
    price = owned_price(session, user, vendor_id, kind, price_id)
    try:
        return serialize(session, VendorPricingService.update(session, price, kind, data.model_dump(exclude_unset=True)), kind)
    except PricingConflict as error:
        raise HTTPException(409, str(error)) from error
    except ValueError as error:
        raise HTTPException(422, str(error)) from error


@router.delete('/{vendor_id}/{kind}/{price_id}', status_code=204)
def delete_price(vendor_id: int, kind: PricingKind, price_id: int, user: dict = Depends(require_role('vendor')), session: Session = Depends(get_db)):
    price = owned_price(session, user, vendor_id, kind, price_id)
    try:
        VendorPricingService.delete(session, price)
    except PricingConflict as error:
        raise HTTPException(409, str(error)) from error
    return Response(status_code=204)
