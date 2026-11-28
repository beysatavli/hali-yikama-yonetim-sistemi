from decimal import Decimal

from fastapi import APIRouter, Depends, HTTPException, Path
from sqlalchemy.orm import Session

from app.auth.vendor_access import has_vendor_role
from app.auth.dependencies import get_current_user_id, require_role
from app.database import get_db
from app.models.campaign import CampaignRedemption
from app.models.order import Order
from app.models.quote import Quote
from app.models.quote_decision import QuoteDecision
from app.models.quote_item import QuoteItem
from app.repositories.quote_repository import QuoteRepository
from app.schemas.quote import QuoteCreate, QuoteDecisionCreate, QuoteItemCreate, QuoteSend, QuoteStainItemsCreate
from app.services.quote_service import QuoteService


router = APIRouter(prefix="/api/quotes", tags=["Quotes"])


def translate_error(error: Exception):
    if isinstance(error, LookupError):
        return HTTPException(status_code=404, detail=str(error))
    if isinstance(error, PermissionError):
        return HTTPException(status_code=403, detail=str(error))
    if isinstance(error, ValueError):
        return HTTPException(status_code=409, detail=str(error))
    return HTTPException(status_code=409, detail="Teklif işlemi veritabanı kurallarına uymuyor.")


def serialize_quote(session: Session, quote: Quote):
    items = QuoteRepository.get_items(session, quote.id)
    decision = QuoteRepository.get_decision(session, quote.id)
    base = sum((item.line_total or Decimal(0) for item in items), Decimal(0))
    pricing = {"total_amount": float(base)}
    if decision is not None and decision.campaign_redemption_id is not None:
        redemption = session.get(CampaignRedemption, decision.campaign_redemption_id)
        pricing = {
            "total_amount": float(decision.total_amount),
            "base_amount": float(redemption.eligible_amount),
            "campaign_discount_amount": float(redemption.discount_amount),
            "campaign_id": redemption.campaign_id,
        }
    return {
        "id": quote.id,
        "order_id": quote.order_id,
        "created_by": quote.created_by,
        "version_number": quote.version_number,
        "quote_type": quote.quote_type,
        "previous_quote_id": quote.previous_quote_id,
        "revision_reason": quote.revision_reason,
        "note": quote.note,
        "status": quote.status,
        "currency": quote.currency,
        "sent_at": quote.sent_at.isoformat() if quote.sent_at else None,
        "expires_at": quote.expires_at.isoformat() if quote.expires_at else None,
        "items": [
            {
                "id": item.id,
                "line_type": item.line_type,
                "description": item.description,
                "pricing_unit": item.pricing_unit,
                "quantity": float(item.quantity),
                "unit_price": float(item.unit_price),
                "line_total": float(item.line_total),
                "order_item_id": item.order_item_id,
                "inspection_id": item.inspection_id,
                "extra_service_id": item.extra_service_id,
                "carpet_type_name": item.carpet_type_name,
                "length_m": float(item.length_m) if item.length_m is not None else None,
                "width_m": float(item.width_m) if item.width_m is not None else None,
                "sqm": float(item.sqm) if item.sqm is not None else None,
            }
            for item in items
        ],
        **pricing,
        "decision": None if decision is None else {
            "id": decision.id,
            "decision": decision.decision,
            "reason": decision.reason,
            "total_amount": float(decision.total_amount),
            "currency": decision.currency,
            "decided_at": decision.decided_at.isoformat(),
        },
    }


@router.post("/", status_code=201)
def create_quote(
    data: QuoteCreate,
    user: dict = Depends(require_role("vendor")),
    session: Session = Depends(get_db),
):
    try:
        quote = QuoteService.create_quote(session, user["user_id"], data.model_dump())
        return serialize_quote(session, quote)
    except Exception as error:
        session.rollback()
        raise translate_error(error)


@router.post("/{quote_id}/items", status_code=201)
def add_quote_item(
    quote_id: int,
    data: QuoteItemCreate,
    user: dict = Depends(require_role("vendor")),
    session: Session = Depends(get_db),
):
    try:
        item = QuoteService.add_item(session, user["user_id"], quote_id, data.model_dump())
        quote = QuoteRepository.get_quote(session, item.quote_id)
        return serialize_quote(session, quote)
    except Exception as error:
        session.rollback()
        raise translate_error(error)


@router.delete("/{quote_id}/items/{item_id}")
def remove_quote_item(
    quote_id: int,
    item_id: int,
    user: dict = Depends(require_role("vendor")),
    session: Session = Depends(get_db),
):
    try:
        quote = QuoteService.remove_item(session, user["user_id"], quote_id, item_id)
        return serialize_quote(session, quote)
    except Exception as error:
        session.rollback()
        raise translate_error(error)


@router.post("/{quote_id}/stain-treatment-items", status_code=201)
def add_stain_treatment_items(
    data: QuoteStainItemsCreate,
    quote_id: int = Path(gt=0, le=2**63 - 1),
    user: dict = Depends(require_role("vendor")),
    session: Session = Depends(get_db),
):
    try:
        quote = QuoteService.add_stain_treatment_items(session, user["user_id"], quote_id, data.inspection_id)
        return serialize_quote(session, quote)
    except Exception as error:
        session.rollback()
        raise translate_error(error) from error


@router.patch("/{quote_id}/send")
def send_quote(
    quote_id: int,
    data: QuoteSend,
    user: dict = Depends(require_role("vendor")),
    session: Session = Depends(get_db),
):
    try:
        quote = QuoteService.send_quote(session, user["user_id"], quote_id, data.expires_at)
        return serialize_quote(session, quote)
    except Exception as error:
        session.rollback()
        raise translate_error(error)


@router.post("/{quote_id}/decision")
def decide_quote(
    quote_id: int,
    data: QuoteDecisionCreate,
    user: dict = Depends(require_role("customer")),
    session: Session = Depends(get_db),
):
    try:
        decision = QuoteService.decide(session, user["user_id"], quote_id, data.model_dump())
        quote = QuoteRepository.get_quote(session, decision.quote_id)
        return serialize_quote(session, quote)
    except Exception as error:
        session.rollback()
        raise translate_error(error)


@router.get("/order/{order_id}")
def list_order_quotes(
    order_id: int,
    user_id: int = Depends(get_current_user_id),
    session: Session = Depends(get_db),
):
    order = session.get(Order, order_id)
    if order is None:
        raise HTTPException(status_code=404, detail="Sipariş bulunamadı.")
    is_customer = order.customer_id == user_id
    is_vendor = has_vendor_role(
        session, user_id, order.vendor_id, {"vendor_owner", "vendor_manager"}
    )
    if not is_customer and not is_vendor:
        raise HTTPException(status_code=404, detail="Teklifler bulunamadı.")
    return [serialize_quote(session, quote) for quote in QuoteRepository.get_order_quotes(session, order_id)]
