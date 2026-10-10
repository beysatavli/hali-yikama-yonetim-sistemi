
from sqlalchemy.orm import Session

from app.models.extra_service import ExtraService
from app.repositories.extra_service_repository import ExtraServiceRepository


class ExtraServiceService:

    @staticmethod
    def get_vendor_services(
        session: Session,
        vendor_id: int
    ):
        return ExtraServiceRepository.get_by_vendor_id(
            session,
            vendor_id
        )

    @staticmethod
    def get_service_by_id(
        session: Session,
        service_id: int
    ):
        service = ExtraServiceRepository.get_by_id(
            session,
            service_id
        )

        if service is None:
            raise ValueError("Ek hizmet bulunamadı.")

        return service

    
    @staticmethod
    def set_active_status(
        session: Session,
        service_id: int,
        is_active: bool
    ):
        service = ExtraServiceRepository.get_by_id(
            session,
            service_id
        )

        if service is None:
            raise ValueError("Ek hizmet bulunamadı.")

        service.is_active = is_active

        return ExtraServiceRepository.update(
            session,
            service
        )


    @staticmethod
    def create_service(
        session: Session,
        service_data: dict
    ):
        service = ExtraService(**service_data)

        return ExtraServiceRepository.create(
            session,
            service
        )

    @staticmethod
    def calculate_price(
        service: ExtraService,
        carpet_count: int = 0,
        total_sqm: float = 0,
        stain_count: int = 0
    ) -> float:
        if carpet_count < 0 or total_sqm < 0 or stain_count < 0:
            raise ValueError("Miktarlar negatif olamaz.")

        if not service.is_active:
            raise ValueError(
                "Pasif ek hizmetler için fiyat hesaplanamaz."
            )

        price = float(service.price)

        if service.pricing_type == "per_carpet":
            amount = price * carpet_count

        elif service.pricing_type == "per_sqm":
            amount = price * total_sqm

        elif service.pricing_type == "per_stain":
            amount = price * stain_count

        elif service.pricing_type == "fixed":
            amount = price

        else:
            raise ValueError("Geçersiz fiyatlandırma türü.")

        return round(amount, 2)
