from sqlalchemy.orm import Session

from app.models.carpet import Carpet
from app.repositories.carpet_repository import CarpetRepository
from app.schemas.carpet import CarpetCreate


class CarpetService:

    @staticmethod
    def get_customer_carpets(session: Session, customer_id: int):
        return CarpetRepository.get_by_customer_id(session, customer_id)

    @staticmethod
    def get_carpet_by_id(
        session: Session,
        carpet_id: int,
        customer_id: int,
    ):
        carpet = CarpetRepository.get_by_id(session, carpet_id)

        if carpet is None or carpet.customer_id != customer_id:
            return None

        return carpet

    @staticmethod
    def create_carpet(
        session: Session,
        customer_id: int,
        carpet_data: CarpetCreate,
    ):
        carpet = Carpet(
            customer_id=customer_id,
            photo_url=carpet_data.photo_url,
            fabric_type=carpet_data.fabric_type,
            length_m=carpet_data.length_m,
            width_m=carpet_data.width_m,
            sqm=carpet_data.sqm,
            quantity=carpet_data.quantity,
            color=carpet_data.color,
            stain_description=carpet_data.stain_description,
            condition_description=carpet_data.condition_description,
            description=carpet_data.description,
        )

        return CarpetRepository.create(session, carpet)

    @staticmethod
    def update_carpet(
        session: Session,
        carpet_id: int,
        customer_id: int,
        carpet_data: CarpetCreate,
    ):
        carpet = CarpetRepository.get_by_id(session, carpet_id)

        if carpet is None or carpet.customer_id != customer_id:
            return None

        carpet.photo_url = carpet_data.photo_url
        carpet.fabric_type = carpet_data.fabric_type
        carpet.length_m = carpet_data.length_m
        carpet.width_m = carpet_data.width_m
        carpet.sqm = carpet_data.sqm
        carpet.quantity = carpet_data.quantity
        carpet.color = carpet_data.color
        carpet.stain_description = carpet_data.stain_description
        carpet.condition_description = carpet_data.condition_description
        carpet.description = carpet_data.description
        carpet.is_user_overridden = True

        return CarpetRepository.update(session, carpet)
