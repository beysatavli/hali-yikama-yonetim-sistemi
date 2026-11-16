from contextlib import contextmanager

from fastapi import APIRouter, Depends, HTTPException, Response
from sqlalchemy.exc import DBAPIError, IntegrityError
from sqlalchemy.orm import Session

from app.auth.dependencies import require_role
from app.database import get_db
from app.routes.orders import serialize_order
from app.routes.quotes import serialize_quote
from app.schemas.order_estimate import OrderEstimatePreview, OrderWithEstimate
from app.services.order_estimate_service import InvalidEstimateRequest, OrderEstimateService


router = APIRouter(prefix="/api/orders", tags=["Order Estimates"])


@contextmanager
def estimate_errors(session):
    try:
        yield
    except (LookupError, PermissionError, InvalidEstimateRequest, ValueError) as error:
        session.rollback()
        status = 404 if isinstance(error, LookupError) else 403 if isinstance(error, PermissionError) else 422 if isinstance(error, InvalidEstimateRequest) else 409
        raise HTTPException(status_code=status, detail=str(error)) from error
    except IntegrityError as error:
        session.rollback()
        raise HTTPException(status_code=409, detail="Sipariş veya ön fiyat mevcut kayıtlarla çakışıyor.") from error
    except DBAPIError as error:
        session.rollback()
        if getattr(error.orig, "sqlstate", None) in {"P0001", "40001", "40P01"}:
            raise HTTPException(status_code=409, detail="Sipariş/ön fiyat kuralı nedeniyle işlem tamamlanamadı.") from error
        raise HTTPException(status_code=503, detail="Sipariş ön fiyat servisine şu anda erişilemiyor.") from error


@router.post("/preview")
def preview_order(data: OrderEstimatePreview, response: Response,
                  user: dict = Depends(require_role("customer")), session: Session = Depends(get_db)):
    response.headers["Cache-Control"] = "private, no-store"
    with estimate_errors(session):
        _, _, preview = OrderEstimateService.calculate(session, user["user_id"], data.model_dump())
        return preview


@router.post("/with-estimate", status_code=201)
def create_order_with_estimate(data: OrderWithEstimate, response: Response,
                               user: dict = Depends(require_role("customer")), session: Session = Depends(get_db)):
    response.headers["Cache-Control"] = "private, no-store"
    with estimate_errors(session):
        order, quote, preview = OrderEstimateService.create_order(session, user["user_id"], data.model_dump())
        return {"order": serialize_order(order), "estimate": serialize_quote(session, quote), "pricing": preview}
