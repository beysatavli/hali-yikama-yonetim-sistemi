from pwdlib import PasswordHash
from sqlalchemy.orm import Session

from app.models.user import User
from app.repositories.user_repository import UserRepository
from app.schemas.user import UserCreate


password_hash = PasswordHash.recommended()


class UserService:

    @staticmethod
    def get_all_users(session: Session):
        return UserRepository.get_all(session)

    @staticmethod
    def create_user(session: Session, user_data: UserCreate):
        hashed_password = password_hash.hash(user_data.password)

        user = User(
            full_name=user_data.full_name,
            phone_number=user_data.phone_number,
            email=user_data.email,
            password_hash=hashed_password,
            role=user_data.role,
        )

        return UserRepository.create(session, user)