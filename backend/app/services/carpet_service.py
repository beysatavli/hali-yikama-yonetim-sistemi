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
            name=carpet_data.name,
            carpet_type_id=carpet_data.carpet_type_id,
            length_m=carpet_data.length_m,
            width_m=carpet_data.width_m,
            color=carpet_data.color,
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

        carpet.name = carpet_data.name
        carpet.carpet_type_id = carpet_data.carpet_type_id
        carpet.length_m = carpet_data.length_m
        carpet.width_m = carpet_data.width_m
        carpet.color = carpet_data.color
        carpet.description = carpet_data.description

        return CarpetRepository.update(session, carpet)
