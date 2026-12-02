from sqlalchemy.orm import Session

from app.auth.appointment_access import require_active_user
from app.models.carpet import Carpet
from app.repositories.carpet_repository import CarpetRepository
from app.schemas.carpet import CarpetCreate


class CarpetService:

    @staticmethod
    def _require_customer(session: Session, customer_id: int):
        customer = require_active_user(session, customer_id)
        if not any(role.code == "customer" for role in customer.roles):
            raise PermissionError("Bu işlem müşteri hesabı gerektirir.")

    @staticmethod
    def get_customer_carpets(session: Session, customer_id: int, *, include_inactive=False):
        CarpetService._require_customer(session, customer_id)
        return CarpetRepository.get_by_customer_id(session, customer_id, include_inactive=include_inactive)

    @staticmethod
    def get_carpet_by_id(
        session: Session,
        carpet_id: int,
        customer_id: int,
        *,
        lock: bool = False,
    ):
        CarpetService._require_customer(session, customer_id)
        carpet = CarpetRepository.get_by_id(session, carpet_id, lock=lock)

        if carpet is None or carpet.customer_id != customer_id:
            return None

        return carpet

    @staticmethod
    def create_carpet(
        session: Session,
        customer_id: int,
        carpet_data: CarpetCreate,
    ):
        CarpetService._require_customer(session, customer_id)
        carpet = Carpet(
            customer_id=customer_id,
            name=carpet_data.name,
            carpet_type_id=carpet_data.carpet_type_id,
            length_m=carpet_data.length_m,
            width_m=carpet_data.width_m,
            color=carpet_data.color,
            texture=carpet_data.texture,
            description=carpet_data.description,
            has_stains=carpet_data.has_stains,
        )

        return CarpetRepository.create(session, carpet)

    @staticmethod
    def update_carpet(
        session: Session,
        carpet_id: int,
        customer_id: int,
        carpet_data: CarpetCreate,
    ):
        CarpetService._require_customer(session, customer_id)
        carpet = CarpetRepository.get_by_id(session, carpet_id, lock=True)

        if carpet is None or carpet.customer_id != customer_id:
            return None

        carpet.name = carpet_data.name
        carpet.carpet_type_id = carpet_data.carpet_type_id
        carpet.length_m = carpet_data.length_m
        carpet.width_m = carpet_data.width_m
        carpet.color = carpet_data.color
        if "texture" in carpet_data.model_fields_set:
            carpet.texture = carpet_data.texture
        carpet.description = carpet_data.description
        if "has_stains" in carpet_data.model_fields_set:
            carpet.has_stains = carpet_data.has_stains

        return CarpetRepository.update(session, carpet)

    @staticmethod
    def set_active(session: Session, carpet_id: int, customer_id: int, is_active: bool):
        CarpetService._require_customer(session, customer_id)
        carpet = CarpetRepository.get_by_id(session, carpet_id, lock=True)
        if carpet is None or carpet.customer_id != customer_id:
            return None
        carpet.is_active = is_active
        return CarpetRepository.update(session, carpet)
