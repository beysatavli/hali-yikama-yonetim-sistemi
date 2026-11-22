from pwdlib import PasswordHash
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.auth.appointment_access import require_active_user
from app.auth.jwt import create_access_token
from app.auth.effective_roles import effective_user_roles
from app.models.user import User
from app.models.role import Role
from app.repositories.user_repository import UserRepository
from app.schemas.user import UserCreate


password_hash = PasswordHash.recommended()


class UserService:

    @staticmethod
    def get_all_users(session: Session):
        return UserRepository.get_all(session)

    @staticmethod
    def create_user(
        session: Session,
        user_data: UserCreate,
        role: str = "customer",
    ):
        # Rol istemciden ASLA alınmaz; yalnızca sunucu tarafındaki çağıran belirler.
        hashed_password = password_hash.hash(user_data.password)

        role_record = session.scalar(select(Role).where(Role.code == role))
        if role_record is None:
            raise ValueError(f"'{role}' rolü veritabanında tanımlı değil.")

        user = User(
            full_name=user_data.full_name,
            phone_number=user_data.phone_number,
            email=user_data.email,
            password_hash=hashed_password,
            roles=[role_record],
        )

        return UserRepository.create(session, user)

    @staticmethod
    def login_user(session: Session, phone_number: str, password: str):
        user = UserRepository.get_by_phone(session, phone_number)

        if not user:
            return None

        if not user.is_active or user.deleted_at is not None:
            return None

        if not password_hash.verify(password, user.password_hash):
            return None

        roles = effective_user_roles(session, user)
        token = create_access_token({
            "user_id": user.id,
            "roles": roles,
        })

        return {
            "access_token": token,
            "token_type": "bearer",
            "user": user,
            "roles": roles,
        }

    @staticmethod
    def get_user_by_id(session: Session, user_id: int):
        return UserRepository.get_by_id(session, user_id)

    @staticmethod
    def update_profile(session: Session, user_id: int, values: dict) -> User:
        user = require_active_user(session, user_id, lock=True)
        for field, value in values.items():
            setattr(user, field, value)
        session.commit()
        return user

    @staticmethod
    def change_password(session: Session, user_id: int, current_password: str, new_password: str):
        user = require_active_user(session, user_id, lock=True)
        if not password_hash.verify(current_password, user.password_hash):
            raise ValueError("Mevcut şifre hatalı.")
        user.password_hash = password_hash.hash(new_password)
        session.commit()
