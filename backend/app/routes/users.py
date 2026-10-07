from fastapi import APIRouter
from sqlalchemy.orm import Session

from app.database import engine
from app.services.user_service import UserService
from app.schemas.user import UserCreate


router = APIRouter(
    prefix="/api/users",
    tags=["Users"]
)


@router.get("/")
def get_users():
    with Session(engine) as session:
        users = UserService.get_all_users(session)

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
        user = UserService.create_user(session, user_data)

        return {
            "id": user.id,
            "full_name": user.full_name,
            "phone_number": user.phone_number,
            "email": user.email,
            "role": user.role,
        }