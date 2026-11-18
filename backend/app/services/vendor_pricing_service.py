from sqlalchemy.exc import IntegrityError
from app.repositories.vendor_pricing_repository import MODELS, VendorPricingRepository


class PricingConflict(ValueError):
    pass


class VendorPricingService:
    @staticmethod
    def serialize(price, kind, name):
        result = {'id': price.id, 'vendor_id': price.vendor_id,
                  'catalog_id': getattr(price, MODELS[kind][2]), 'name': name,
                  'is_active': price.is_active}
        if kind == 'areas':
            result.update({key: float(getattr(price, key)) for key in ('pickup_fee', 'delivery_fee', 'return_fee')})
        else:
            result.update(unit_price=float(price.unit_price), pricing_unit=price.pricing_unit)
        return result

    @staticmethod
    def create(session, vendor_id, kind, data):
        model, catalog, key = MODELS[kind]
        item = session.get(catalog, data['catalog_id'])
        if item is None or (kind != 'areas' and not item.is_active):
            raise LookupError('Seçilen katalog kaydı bulunamadı veya pasif.')
        fields = ('pickup_fee', 'delivery_fee', 'return_fee') if kind == 'areas' else ('unit_price', 'pricing_unit')
        price = model(vendor_id=vendor_id, **{key: item.id}, **{k: data[k] for k in fields})
        try:
            return VendorPricingRepository.save(session, price)
        except IntegrityError as error:
            session.rollback()
            raise PricingConflict('Bu tür veya bölge için fiyat kaydı zaten var. Mevcut kaydı düzenleyin veya aktifleştirin.') from error

    @staticmethod
    def update(session, price, kind, data):
        fields = {'pickup_fee', 'delivery_fee', 'return_fee', 'is_active'} if kind == 'areas' else {'unit_price', 'pricing_unit', 'is_active'}
        if not data or any(k not in fields or v is None for k, v in data.items()):
            raise ValueError('Geçerli bir fiyat, birim veya durum alanı gönderin; boş değer kullanmayın.')
        for key, value in data.items():
            setattr(price, key, value)
        try:
            return VendorPricingRepository.save(session, price)
        except IntegrityError as error:
            session.rollback()
            raise PricingConflict('Fiyat değişikliği veritabanı kurallarına uymuyor.') from error

    @staticmethod
    def delete(session, price):
        try:
            session.delete(price)
            session.commit()
        except IntegrityError as error:
            session.rollback()
            raise PricingConflict('Bu fiyat başka kayıtlarda kullanılıyor. Silmek yerine pasifleştirin.') from error
