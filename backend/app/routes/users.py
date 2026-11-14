from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session
from sqlalchemy.exc import IntegrityError

from app.auth.dependencies import get_current_user_id, require_role
from app.auth.effective_roles import effective_user_roles
from app.database import engine
from app.services.user_service import UserService
from app.schemas.user import UserCreate


router = APIRouter(
    prefix="/api/users",
    tags=["Users"]
)


@router.get("/", dependencies=[Depends(require_role("admin"))])
def get_users():
    with Session(engine) as session:
        users = UserService.get_all_users(session)

        return [
            {
                "id": user.id,
                "full_name": user.full_name,
                "phone_number": user.phone_number,
                "email": user.email,
                "roles": [role.code for role in user.roles],
            }
            for user in users
        ]



def register_user(user_data: UserCreate, role: str):
    with Session(engine) as session:
        try:
            if role == "customer":
                user = UserService.create_user(session, user_data)
            else:
                user = UserService.create_user(session, user_data, role=role)
        except IntegrityError:
            raise HTTPException(
                status_code=409,
                detail="Bu telefon numarası veya e-posta adresi zaten kullanılıyor.",
            )

        return {
            "id": user.id,
            "full_name": user.full_name,
            "phone_number": user.phone_number,
            "email": user.email,
            "roles": [item.code for item in user.roles],
        }


@router.post("/")
def create_user(user_data: UserCreate):
    return register_user(user_data, "customer")


# Firma hesabı kaydı. Gövde müşteri kaydıyla aynıdır (rol alanı gönderilemez);
# rolü sunucu "vendor" olarak atar. Firma profili sonrasında POST /api/vendors/
# ile oluşturulur. Admin hesabı API'den açılamaz: `python -m app.scripts.create_admin`.
@router.post("/vendor")
def create_vendor_user(user_data: UserCreate):
    return register_user(user_data, "vendor_owner")



@router.get("/me")
def get_current_user(user_id: int = Depends(get_current_user_id)):
    with Session(engine) as session:
        user = UserService.get_user_by_id(session, user_id)

        if not user or not user.is_active or user.deleted_at is not None:
            raise HTTPException(
                status_code=404,
                detail="Kullanıcı bulunamadı.",
            )

        return {
            "id": user.id,
            "full_name": user.full_name,
            "phone_number": user.phone_number,
            "email": user.email,
            "roles": effective_user_roles(session, user),
        }
