from app.models.vendor_extra_service_price import VendorExtraServicePrice
from app.repositories.extra_service_repository import ExtraServiceRepository
from sqlalchemy.orm import Session


class ExtraServiceService:
    @staticmethod
    def get_catalog(session: Session):
        return ExtraServiceRepository.get_catalog(session)

    @staticmethod
    def get_vendor_services(session: Session, vendor_id: int):
        return ExtraServiceRepository.get_by_vendor_id(session, vendor_id)

    @staticmethod
    def get_price_by_id(session: Session, price_id: int):
        price = ExtraServiceRepository.get_price_by_id(session, price_id)
        if price is None:
            raise ValueError("Ek hizmet tarifesi bulunamadı.")
        return price

    @staticmethod
    def create_price(session: Session, price_data: dict):
        service = ExtraServiceRepository.get_catalog_item(
            session, price_data["extra_service_id"]
        )
        if service is None or not service.is_active:
            raise ValueError("Ek hizmet bulunamadı veya etkin değil.")
        return ExtraServiceRepository.create_price(
            session, VendorExtraServicePrice(**price_data)
        )

    @staticmethod
    def set_active_status(session: Session, price_id: int, is_active: bool):
        price = ExtraServiceService.get_price_by_id(session, price_id)
        price.is_active = is_active
        return ExtraServiceRepository.save_price(session, price)

    @staticmethod
    def calculate_price(
        price: VendorExtraServicePrice,
        carpet_count: int = 0,
        total_sqm: float = 0,
        stain_count: int = 0,
    ) -> float:
        if carpet_count < 0 or total_sqm < 0 or stain_count < 0:
            raise ValueError("Miktarlar negatif olamaz.")
        if not price.is_active:
            raise ValueError("Pasif ek hizmet tarifeleri için fiyat hesaplanamaz.")

        amount = float(price.unit_price)
        if price.pricing_unit == "per_carpet":
            amount *= carpet_count
        elif price.pricing_unit == "per_sqm":
            amount *= total_sqm
        elif price.pricing_unit == "per_stain":
            amount *= stain_count
        elif price.pricing_unit != "fixed":
            raise ValueError("Geçersiz fiyatlandırma birimi.")
        return round(amount, 2)
