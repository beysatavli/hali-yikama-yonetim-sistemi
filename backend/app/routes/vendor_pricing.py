from contextlib import contextmanager
from typing import NamedTuple

from fastapi import APIRouter, Depends, HTTPException, Response
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.auth.dependencies import get_current_user_id
from app.auth.vendor_resources import STAFF_MANAGERS, resource_vendor
from app.database import get_db
from app.models.carpet_type import CarpetType
from app.models.extra_service import ExtraService
from app.models.stain_type import StainType
from app.models.vendor_extra_service_price import VendorExtraServicePrice
from app.models.vendor_service import VendorServiceModel
from app.models.vendor_stain_price import VendorStainPrice
from app.routes.vendor_resource_errors import vendor_resource_errors
from app.schemas.vendor_pricing import PriceCreate, PriceUpdate, PricingKind
from app.services.vendor_discovery_service import MAX_MONEY


router = APIRouter(prefix="/api/vendor-pricing", tags=["Vendor Pricing"])


class Tariff(NamedTuple):
    model: type[VendorServiceModel | VendorStainPrice | VendorExtraServicePrice]
    catalog: type[CarpetType | StainType | ExtraService]
    catalog_key: str
    price_key: str


TARIFFS = {
    "carpets": Tariff(VendorServiceModel, CarpetType, "carpet_type_id", "price_per_sqm"),
    "stains": Tariff(VendorStainPrice, StainType, "stain_type_id", "unit_price"),
    "extras": Tariff(VendorExtraServicePrice, ExtraService, "extra_service_id", "unit_price"),
}


@contextmanager
def pricing_errors(session):
    with vendor_resource_errors(session):
        try:
            yield
        except IntegrityError as error:
            session.rollback()
            raise HTTPException(409, detail="Tarife mevcut kayıtlarla çakışıyor.") from error


def serialize(tariff, price, catalog):
    amount = getattr(price, tariff.price_key)
    return {
        "id": price.id,
        "catalog_id": catalog.id,
        "name": catalog.name,
        "catalog_active": catalog.is_active,
        "unit_price": float(amount) if amount.is_finite() and 0 <= amount <= MAX_MONEY else None,
        "pricing_unit": getattr(price, "pricing_unit", "per_sqm"),
        "is_active": price.is_active,
    }


def validate_unit(tariff, unit):
    if tariff.model is VendorServiceModel and unit not in (None, "per_sqm"):
        raise HTTPException(422, detail="Halı yıkama tarifesi m² başına tanımlanmalıdır.")


def price_row(session, tariff, vendor_id, price_id):
    model = tariff.model
    row = session.execute(
        select(model, tariff.catalog).join(tariff.catalog, tariff.catalog.id == getattr(model, tariff.catalog_key))
        .where(model.id == price_id, model.vendor_id == vendor_id).with_for_update(of=model)
    ).one_or_none()
    if row is None:
        raise LookupError("Tarife bulunamadı.")
    return row


@router.get("/{vendor_id}/{kind}")
def list_prices(vendor_id: int, kind: PricingKind, user_id: int = Depends(get_current_user_id),
                session: Session = Depends(get_db)):
    tariff = TARIFFS[kind]
    with pricing_errors(session):
        resource_vendor(session, user_id, vendor_id, STAFF_MANAGERS)
        catalog = session.scalars(select(tariff.catalog).where(tariff.catalog.is_active.is_(True))
                                  .order_by(tariff.catalog.name, tariff.catalog.id)).all()
        rows = session.execute(
            select(tariff.model, tariff.catalog)
            .join(tariff.catalog, tariff.catalog.id == getattr(tariff.model, tariff.catalog_key))
            .where(tariff.model.vendor_id == vendor_id).order_by(tariff.catalog.name, tariff.model.id)
        )
        return {
            "catalog": [{"id": item.id, "name": item.name} for item in catalog],
            "prices": [serialize(tariff, price, item) for price, item in rows],
        }


@router.post("/{vendor_id}/{kind}", status_code=201)
def create_price(vendor_id: int, kind: PricingKind, data: PriceCreate,
                 user_id: int = Depends(get_current_user_id), session: Session = Depends(get_db)):
    tariff = TARIFFS[kind]
    with pricing_errors(session):
        resource_vendor(session, user_id, vendor_id, STAFF_MANAGERS, lock=True)
        validate_unit(tariff, data.pricing_unit)
        catalog = session.get(tariff.catalog, data.catalog_id)
        if catalog is None or not catalog.is_active:
            raise LookupError("Etkin katalog kaydı bulunamadı.")
        if session.scalar(select(tariff.model.id).where(
            tariff.model.vendor_id == vendor_id, getattr(tariff.model, tariff.catalog_key) == data.catalog_id,
        )) is not None:
            raise ValueError("Bir tarife zaten var. Mevcut kaydı düzenleyin veya aktifleştirin.")
        fields = {tariff.catalog_key: data.catalog_id, tariff.price_key: data.unit_price}
        if kind != "carpets":
            fields["pricing_unit"] = data.pricing_unit
        price = tariff.model(vendor_id=vendor_id, **fields)
        session.add(price)
        session.flush()
        result = serialize(tariff, price, catalog)
        session.commit()
        return result


@router.patch("/{vendor_id}/{kind}/{price_id}")
def update_price(vendor_id: int, kind: PricingKind, price_id: int, data: PriceUpdate,
                 user_id: int = Depends(get_current_user_id), session: Session = Depends(get_db)):
    tariff = TARIFFS[kind]
    with pricing_errors(session):
        resource_vendor(session, user_id, vendor_id, STAFF_MANAGERS, lock=True)
        price, catalog = price_row(session, tariff, vendor_id, price_id)
        validate_unit(tariff, data.pricing_unit)
        if data.unit_price is not None:
            setattr(price, tariff.price_key, data.unit_price)
        if kind != "carpets" and data.pricing_unit is not None:
            price.pricing_unit = data.pricing_unit
        if data.is_active is not None:
            price.is_active = data.is_active
        result = serialize(tariff, price, catalog)
        if data.is_active is True and (not catalog.is_active or result["unit_price"] is None):
            raise ValueError("Tarifeyi açmak için etkin bir katalog kaydı ve geçerli tutar gerekir.")
        session.commit()
        return result


@router.delete("/{vendor_id}/{kind}/{price_id}", status_code=204)
def delete_price(vendor_id: int, kind: PricingKind, price_id: int,
                 user_id: int = Depends(get_current_user_id), session: Session = Depends(get_db)):
    with pricing_errors(session):
        resource_vendor(session, user_id, vendor_id, STAFF_MANAGERS, lock=True)
        price, _ = price_row(session, TARIFFS[kind], vendor_id, price_id)
        session.delete(price)
        session.commit()
        return Response(status_code=204)
