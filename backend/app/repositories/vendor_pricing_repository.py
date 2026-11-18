from sqlalchemy import select
from app.models.stain_type import StainType
from app.models.extra_service import ExtraService
from app.models.vendor_stain_price import VendorStainPrice
from app.models.vendor_extra_service_price import VendorExtraServicePrice
from app.models.vendor_service_area import City, District, VendorServiceArea

# İsimler ve fiyatlar mevcut PostgreSQL tablolarından okunur.
MODELS = {
    'stains': (VendorStainPrice, StainType, 'stain_type_id'),
    'extras': (VendorExtraServicePrice, ExtraService, 'extra_service_id'),
    'areas': (VendorServiceArea, District, 'district_id'),
}


class VendorPricingRepository:
    @staticmethod
    def catalog(session, kind):
        _, catalog, _ = MODELS[kind]
        if kind == 'areas':
            return session.execute(select(District, City.name).join(City).order_by(City.name, District.name)).all()
        return session.scalars(select(catalog).where(catalog.is_active.is_(True)).order_by(catalog.name)).all()

    @staticmethod
    def list_prices(session, vendor_id, kind):
        model, catalog, key = MODELS[kind]
        return session.execute(
            select(model, catalog.name).join(catalog, catalog.id == getattr(model, key))
            .where(model.vendor_id == vendor_id).order_by(model.id)
        ).all()

    @staticmethod
    def get(session, kind, price_id):
        return session.get(MODELS[kind][0], price_id)

    @staticmethod
    def save(session, price):
        session.add(price)
        session.commit()
        session.refresh(price)
        return price
