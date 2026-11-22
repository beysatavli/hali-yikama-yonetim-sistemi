from typing import Annotated

from fastapi import APIRouter, Depends, Response
from pydantic import BaseModel
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.auth.admin import active_admin
from app.database import get_db
from app.models.order import Order
from app.models.user import User
from app.models.vendor import Vendor


router = APIRouter(prefix="/api/admin/overview", tags=["Admin Overview"], dependencies=[Depends(active_admin)])


class AdminOverview(BaseModel):
    total_vendors: int
    total_users: int
    total_orders: int
    pending_vendor_applications: int


@router.get("", response_model=AdminOverview)
def overview(response: Response, session: Annotated[Session, Depends(get_db)]):
    user_count = select(func.count()).select_from(User).where(User.deleted_at.is_(None)).scalar_subquery()
    order_count = select(func.count()).select_from(Order).scalar_subquery()
    counts = (
        select(
            func.count().label("total_vendors"),
            user_count.label("total_users"),
            order_count.label("total_orders"),
            func.count().filter(Vendor.status == "pending").label("pending_vendor_applications"),
        )
        .select_from(Vendor)
        .where(Vendor.deleted_at.is_(None))
    )
    response.headers["Cache-Control"] = "no-store"
    return AdminOverview.model_validate(session.execute(counts).mappings().one())
