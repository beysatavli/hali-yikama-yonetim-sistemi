from sqlalchemy.orm import Session

from app.models.stain import Stain
from app.repositories.stain_repository import StainRepository
from app.schemas.stain import StainCreate


class StainService:

    @staticmethod
    def get_stains_by_carpet(
        session: Session,
        carpet_id: int
    ):
        return StainRepository.get_by_carpet_id(
            session,
            carpet_id
        )

    @staticmethod
    def get_stain_by_id(
        session: Session,
        stain_id: int
    ):
        return StainRepository.get_by_id(
            session,
            stain_id
        )

    @staticmethod
    def create_stain(
        session: Session,
        stain_data: StainCreate
    ):
        stain = Stain(
            carpet_id=stain_data.carpet_id,
            stain_type=stain_data.stain_type,
            region=stain_data.region,
            quantity=stain_data.quantity,
            photo_url=stain_data.photo_url,
            description=stain_data.description,
        )

        return StainRepository.create(
            session,
            stain
        )