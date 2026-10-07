from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models.user import User


class UserRepository:

    @staticmethod
    def get_all(session: Session):
        return session.scalars(select(User)).all()

    @staticmethod
    def create(session: Session, user: User):
        session.add(user)
        session.commit()
        session.refresh(user)

        return user