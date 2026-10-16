from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models.user import User


class UserRepository:

    @staticmethod
    def get_all(session: Session):
        return session.scalars(select(User)).all()


    @staticmethod
    def create(session: Session, user: User):
        try:
            session.add(user)
            session.commit()
            session.refresh(user)
            return user
        except Exception:
            session.rollback()
            raise


        return user

    @staticmethod
    def get_by_phone(session: Session, phone_number: str):
        return session.scalar(
            select(User).where(User.phone_number == phone_number)
        )

    @staticmethod
    def get_by_id(session: Session, user_id: int):
        return session.get(User, user_id)