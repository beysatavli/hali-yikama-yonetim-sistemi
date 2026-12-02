from fastapi import APIRouter, Depends, HTTPException, Response
from sqlalchemy.orm import Session
from sqlalchemy.exc import IntegrityError

from app.auth.admin import active_admin
from app.auth.dependencies import get_current_user_id
from app.auth.effective_roles import effective_user_roles
from app.database import engine, get_db
from app.services.user_service import UserService
from app.schemas.user import UserCreate, UserPasswordChange, UserProfileUpdate


router = APIRouter(
    prefix="/api/users",
    tags=["Users"]
)


@router.get("/", dependencies=[Depends(active_admin)])
def get_users(response: Response, session: Session = Depends(get_db)):
    response.headers["Cache-Control"] = "no-store"
    return [
        {
            "id": user.id,
            "full_name": user.full_name,
            "phone_number": user.phone_number,
            "email": user.email,
            "roles": [role.code for role in user.roles],
        }
        for user in UserService.get_all_users(session)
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
def get_current_user(user_id: int = Depends(get_current_user_id), session: Session = Depends(get_db)):
    user = UserService.get_user_by_id(session, user_id)
    if not user or not user.is_active or user.deleted_at is not None:
        raise HTTPException(status_code=404, detail="Kullanıcı bulunamadı.")
    return serialize_profile(session, user)


def serialize_profile(session: Session, user):
    return {
        "id": user.id,
        "full_name": user.full_name,
        "phone_number": user.phone_number,
        "email": user.email,
        "roles": effective_user_roles(session, user),
    }


@router.patch("/me")
def update_current_user(
    data: UserProfileUpdate,
    user_id: int = Depends(get_current_user_id),
    session: Session = Depends(get_db),
):
    try:
        user = UserService.update_profile(session, user_id, data.model_dump(exclude_unset=True))
    except PermissionError as error:
        raise HTTPException(status_code=404, detail="Kullanıcı bulunamadı.") from error
    except IntegrityError as error:
        session.rollback()
        raise HTTPException(
            status_code=409, detail="Bu telefon numarası veya e-posta adresi zaten kullanılıyor."
        ) from error
    return serialize_profile(session, user)


@router.post("/me/password", status_code=204)
def change_current_password(
    data: UserPasswordChange,
    user_id: int = Depends(get_current_user_id),
    session: Session = Depends(get_db),
):
    try:
        UserService.change_password(session, user_id, data.current_password, data.new_password)
    except PermissionError as error:
        raise HTTPException(status_code=404, detail="Kullanıcı bulunamadı.") from error
    except ValueError as error:
        raise HTTPException(status_code=403, detail=str(error)) from error
    return Response(status_code=204)
