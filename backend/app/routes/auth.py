from fastapi import APIRouter, HTTPException
from sqlalchemy.orm import Session

from app.database import engine
from app.schemas.user import UserLogin
from app.services.user_service import UserService


router = APIRouter(
    prefix="/api/auth",
    tags=["Authentication"]
)


@router.post("/login")
def login(user_data: UserLogin):
    with Session(engine) as session:
        result = UserService.login_user(
            session,
            user_data.phone_number,
            user_data.password,
        )

        if not result:
            raise HTTPException(
                status_code=401,
                detail="Telefon numarası veya şifre hatalı."
            )

        return {
            "access_token": result["access_token"],
            "token_type": result["token_type"],
            "user": {
                "id": result["user"].id,
                "full_name": result["user"].full_name,
                "phone_number": result["user"].phone_number,
                "email": result["user"].email,
                "roles": result.get("roles", [role.code for role in result["user"].roles]),
            }
        }
