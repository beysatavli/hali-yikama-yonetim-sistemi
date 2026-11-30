from io import BytesIO
from decimal import Decimal
from uuid import UUID

import qrcode
from fastapi import APIRouter, Depends, Query, Response
from sqlalchemy.orm import Session

from app.auth.dependencies import get_current_user_id
from app.database import get_db
from app.routes.carpet import carpet_errors, serialize_carpet
from app.routes.evidence import serialize_item_evidence, serialize_photo, serialize_record
from app.routes.inspections import serialize_inspection
from app.routes.private_uploads import PRIVATE_HEADERS
from app.routes.quotes import serialize_quote
from app.routes.stain import serialize_stain
from app.schemas.appointment import AppointmentRead
from app.schemas.payment import CustomerPaymentStatus
from app.schemas.transport_task import TransportTaskHistoryRead
from app.services.tracking_service import TrackingService


router = APIRouter(tags=["Carpet Tracking"])


def tracking_payload(item, order):
    return {
        "order_item_id": item.id, "carpet_id": item.carpet_id,
        "order_id": order.id, "order_number": order.order_number,
        "vendor_id": order.vendor_id, "status": order.status,
        "tracking_code": str(item.tracking_code),
        "declared_name": item.declared_name,
        "declared_carpet_type_id": item.declared_carpet_type_id,
        "declared_color": item.declared_color,
        "declared_length_m": item.declared_length_m, "declared_width_m": item.declared_width_m,
        "declared_sqm": item.declared_sqm, "created_at": item.created_at,
        "qr_payload": f"hali-yikama:order-item:{item.tracking_code}",
        "qr_url": f"/api/order-items/{item.id}/qr",
    }


@router.get("/api/order-items/by-code/{tracking_code}")
def resolve_tracking_code(tracking_code: UUID, response: Response, user_id: int = Depends(get_current_user_id),
                          session: Session = Depends(get_db)):
    with carpet_errors(session):
        item, order, actor = TrackingService.get_item(session, user_id, tracking_code=tracking_code)
        payload = tracking_payload(item, order)
        if actor == "facility":
            details = TrackingService.facility_details(session, user_id, item, order)
            inspection = details["inspection"]
            details["inspection"] = serialize_inspection(inspection) if inspection is not None else None
            details["evidence"] = serialize_item_evidence(session, *details["evidence"])
            payload["facility"] = details
    response.headers.update(PRIVATE_HEADERS)
    return payload


@router.get("/api/order-items/{item_id}/tracking")
def get_item_tracking(item_id: int, user_id: int = Depends(get_current_user_id),
                      session: Session = Depends(get_db)):
    with carpet_errors(session):
        item, order, _ = TrackingService.get_item(session, user_id, item_id=item_id)
        return tracking_payload(item, order)


@router.get("/api/order-items/{item_id}/qr")
def get_item_qr(item_id: int, user_id: int = Depends(get_current_user_id),
                session: Session = Depends(get_db)):
    with carpet_errors(session):
        item, _, _ = TrackingService.get_item(session, user_id, item_id=item_id)
        image = qrcode.make(f"hali-yikama:order-item:{item.tracking_code}")
        output = BytesIO()
        image.save(output, format="PNG")
        return Response(output.getvalue(), media_type="image/png", headers={
            "Cache-Control": "private, no-store",
            "X-Content-Type-Options": "nosniff",
            "Content-Disposition": f'inline; filename="carpet-{item.id}-qr.png"',
        })


def serialize_service_history(session, entry):
    item, order = entry["item"], entry["order"]
    quotes = []
    for quote in entry["quotes"]:
        payload = serialize_quote(session, quote)
        payload["order_total_amount"] = payload.pop("total_amount")
        payload["items"] = [line for line in payload["items"] if line["order_item_id"] == item.id]
        payload["carpet_total_amount"] = float(sum(
            (Decimal(str(line["line_total"])) for line in payload["items"]), Decimal(0),
        ))
        if payload["quote_type"] == "final":
            payload["evidence_url"] = f"/api/evidence/quote/{quote.id}"
        quotes.append(payload)
    return {
        **tracking_payload(item, order), "company_name": entry["company_name"],
        "inspections": [serialize_inspection(row) for row in entry["inspections"]],
        "quotes": quotes,
        "order_payments": [CustomerPaymentStatus.model_validate(row).model_dump(mode="json")
                           for row in entry["payments"]],
        "photos": [serialize_photo(photo, media) for photo, media in entry["photos"]],
        "stains": [serialize_stain(row) for row in entry["stains"]],
        "damages": [serialize_record(row) for row in entry["damages"]],
        "photo_links": [serialize_record(row) for row in entry["links"]],
        "appointments": [AppointmentRead.model_validate(row).model_dump() for row in entry["appointments"]],
        "transport_tasks": [{
            "task_id": task.id, "appointment_id": task.appointment_id, "status": task.status,
            "history": [TransportTaskHistoryRead.model_validate(row).model_dump()
                        for row in entry["task_history"] if row.task_id == task.id],
        } for task in entry["tasks"]],
    }


@router.get("/api/carpets/{carpet_id}/passport")
def get_carpet_passport(carpet_id: int, response: Response, offset: int = Query(default=0, ge=0),
                        limit: int = Query(default=20, ge=1, le=100),
                        user_id: int = Depends(get_current_user_id), session: Session = Depends(get_db)):
    with carpet_errors(session):
        carpet, history, has_more = TrackingService.passport(session, user_id, carpet_id, offset=offset, limit=limit)
        response.headers.update(PRIVATE_HEADERS)
        return {
            "carpet": serialize_carpet(carpet), "history": [serialize_service_history(session, entry) for entry in history],
            "offset": offset, "limit": limit, "has_more": has_more,
        }
