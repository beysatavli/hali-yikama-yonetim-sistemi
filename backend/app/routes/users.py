from fastapi import APIRouter
from sqlalchemy import select
from sqlalchemy.orm import Session
from pwdlib import PasswordHash

from app.database import engine
from app.models.user import User
from app.schemas.user import UserCreate

password_hash = PasswordHash.recommended()

router = APIRouter(
    prefix="/api/users",
    tags=["Users"]
)


@router.get("/")
def get_users():
    with Session(engine) as session:
        users = session.scalars(select(User)).all()

        return [
            {
                "id": user.id,
                "full_name": user.full_name,
                "phone_number": user.phone_number,
                "email": user.email,
                "role": user.role,
            }
            for user in users
        ]



@router.post("/")
def create_user(user_data: UserCreate):
    with Session(engine) as session:
        hashed_password = password_hash.hash(user_data.password)

        user = User(
            full_name=user_data.full_name,
            phone_number=user_data.phone_number,
            email=user_data.email,
            password_hash=hashed_password,
            role=user_data.role,
        )

        session.add(user)
        session.commit()
        session.refresh(user)

        return {
            "id": user.id,
            "full_name": user.full_name,
            "phone_number": user.phone_number,
            "email": user.email,
            "role": user.role,
        }