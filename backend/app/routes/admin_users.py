from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, Path, Query, Response
from sqlalchemy.orm import Session

from app.auth.admin import active_admin
from app.database import get_db
from app.schemas.admin_user import AdminUserDetail, AdminUserPage
from app.services.admin_user_service import get_admin_user, list_admin_users


router = APIRouter(prefix="/api/admin/users", tags=["Admin Users"], dependencies=[Depends(active_admin)])


@router.get("", response_model=AdminUserPage)
def users(
    response: Response,
    session: Annotated[Session, Depends(get_db)],
    q: Annotated[str | None, Query(max_length=254, pattern=r"^[^\x00]*$")] = None,
    role: Annotated[str | None, Query(min_length=1, max_length=50, pattern=r"^[^\x00]+$")] = None,
    is_active: bool | None = None,
    offset: Annotated[int, Query(ge=0, le=2**63 - 1)] = 0,
    limit: Annotated[int, Query(ge=1, le=100)] = 25,
):
    response.headers["Cache-Control"] = "no-store"
    return list_admin_users(session, q=q.strip() if q else None, role=role, is_active=is_active, offset=offset, limit=limit)


@router.get("/{user_id}", response_model=AdminUserDetail)
def user_detail(
    response: Response,
    session: Annotated[Session, Depends(get_db)],
    user_id: Annotated[int, Path(gt=0, le=2**63 - 1)],
):
    user = get_admin_user(session, user_id)
    if user is None:
        raise HTTPException(404, detail="Kullanıcı bulunamadı.", headers={"Cache-Control": "no-store"})
    response.headers["Cache-Control"] = "no-store"
    return user
