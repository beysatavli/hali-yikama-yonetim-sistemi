
from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from app.database import get_db
from app.schemas.order import OrderCreate
from app.services.order_service import OrderService
from app.enums.order_status import OrderStatus

router = APIRouter(
    prefix="/api/orders",
    tags=["Orders"]
)



@router.post("/", status_code=201)
def create_order(
    order_data: OrderCreate,
    session: Session = Depends(get_db)
):
    try:
        return OrderService.create_order(
            session,
            order_data.model_dump()
        )
    except ValueError as error:
        session.rollback()
        message = str(error)

        if message == "Müşteri bulunamadı.":
            status_code = 404
        elif message == "Bu kullanıcı müşteri rolüne sahip değil.":
            status_code = 403
        elif message == "Firma bulunamadı veya aktif değil.":
            status_code = 404
        else:
            status_code = 422

        raise HTTPException(
            status_code=status_code,
            detail=message
        )
    except Exception:
        session.rollback()
        raise HTTPException(
            status_code=500,
            detail="Sipariş oluşturulurken bir hata oluştu."
        )



@router.get("/{order_id}")
def get_order(
    order_id: int,
    session: Session = Depends(get_db)
):
    try:
        return OrderService.get_order(session, order_id)
    except ValueError as error:
        raise HTTPException(
            status_code=404,
            detail=str(error)
        )


@router.get("/customer/{customer_id}")
def get_customer_orders(
    customer_id: int,
    session: Session = Depends(get_db)
):
    return OrderService.get_customer_orders(session, customer_id)


@router.get("/vendor/{vendor_id}")
def get_vendor_orders(
    vendor_id: int,
    session: Session = Depends(get_db)
):
    return OrderService.get_vendor_orders(session, vendor_id)


@router.patch("/{order_id}/status")
def update_order_status(
    order_id: int,
    new_status: OrderStatus,
    session: Session = Depends(get_db)
):
    try:
        return OrderService.update_order_status(
            session,
            order_id,
            new_status
        )
    except ValueError as error:
        raise HTTPException(
            status_code=404 if str(error) == "Sipariş bulunamadı." else 422,
            detail=str(error)
        )

    
@router.post("/{order_id}/approve-price")
def approve_order_price(
    order_id: int,
    session: Session = Depends(get_db)
):
    try:
        return OrderService.approve_order_price(session, order_id)
    except ValueError as error:
        raise HTTPException(
            status_code=404 if str(error) == "Sipariş bulunamadı." else 422,
            detail=str(error)
        )


