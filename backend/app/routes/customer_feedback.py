from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, Path, Query, Response
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.auth.admin import active_admin
from app.auth.appointment_access import require_active_user
from app.auth.dependencies import get_current_user_id, require_role
from app.database import get_db
from app.enums.order_status import OrderStatus
from app.models.customer_feedback import CustomerComplaint, UserNotification, VendorReview
from app.models.vendor import Vendor
from app.routes.audit_request import AuditRequestId
from app.schemas.customer_feedback import (
    ComplaintCreate, ComplaintRead, ComplaintStatus, ComplaintUpdate, FeedbackPage,
    NotificationRead, PublicReviewRead, ReviewCreate, ReviewRead,
)
from app.services.admin_audit_service import record_admin_action
from app.services.order_policy_service import customer_order


router = APIRouter(prefix="/api", tags=["Customer feedback"])
Db = Annotated[Session, Depends(get_db)]
Customer = Annotated[dict, Depends(require_role("customer"))]
AdminId = Annotated[int, Depends(active_admin)]
UserId = Annotated[int, Depends(get_current_user_id)]
ResourceId = Annotated[int, Path(gt=0, le=2**63 - 1)]
Offset = Annotated[int, Query(ge=0, le=2**63 - 1)]
Limit = Annotated[int, Query(ge=1, le=100)]


def owned_order(db: Session, order_id: int, customer: dict, *, lock: bool = False):
    try:
        return customer_order(db, order_id, customer["user_id"], lock=lock)
    except LookupError as error:
        raise HTTPException(404, detail=str(error)) from error
    except PermissionError as error:
        raise HTTPException(403, detail=str(error)) from error


def list_page(db: Session, statement, offset: int, limit: int):
    rows = db.scalars(statement.offset(offset).limit(limit + 1)).all()
    return {"items": rows[:limit], "has_more": len(rows) > limit}


@router.post("/orders/{order_id}/review", response_model=ReviewRead, status_code=201)
def create_review(order_id: ResourceId, body: ReviewCreate, customer: Customer, db: Db):
    order = owned_order(db, order_id, customer, lock=True)
    if order.status != OrderStatus.DELIVERED:
        raise HTTPException(409, detail="Değerlendirme için önce teslimi onaylayın.")
    existing = db.scalar(select(VendorReview).where(VendorReview.order_id == order.id))
    if existing:
        if (existing.rating, existing.review_text) == (body.rating, body.review_text):
            return existing
        raise HTTPException(409, detail="Bu sipariş daha önce değerlendirildi.")
    review = VendorReview(order_id=order.id, customer_id=order.customer_id, vendor_id=order.vendor_id, **body.model_dump())
    db.add(review)
    db.commit()
    db.refresh(review)
    return review


@router.get("/vendors/{vendor_id}/reviews", response_model=FeedbackPage[PublicReviewRead])
def vendor_reviews(vendor_id: ResourceId, db: Db, offset: Offset = 0, limit: Limit = 25):
    vendor = db.get(Vendor, vendor_id)
    if vendor is None or vendor.status != "approved" or vendor.deleted_at is not None:
        raise HTTPException(404, detail="Firma bulunamadı.")
    statement = select(VendorReview).where(VendorReview.vendor_id == vendor_id).order_by(
        VendorReview.created_at.desc(), VendorReview.id.desc(),
    )
    return list_page(db, statement, offset, limit)


@router.get("/admin/reviews", response_model=FeedbackPage[ReviewRead], dependencies=[Depends(active_admin)])
def admin_reviews(response: Response, db: Db, offset: Offset = 0, limit: Limit = 25):
    response.headers["Cache-Control"] = "no-store"
    statement = select(VendorReview).order_by(VendorReview.created_at.desc(), VendorReview.id.desc())
    return list_page(db, statement, offset, limit)


@router.post("/orders/{order_id}/complaints", response_model=ComplaintRead, status_code=201)
def open_complaint(order_id: ResourceId, body: ComplaintCreate, customer: Customer, db: Db):
    order = owned_order(db, order_id, customer)
    complaint = CustomerComplaint(
        order_id=order.id, customer_id=order.customer_id, vendor_id=order.vendor_id, **body.model_dump(),
    )
    db.add(complaint)
    db.commit()
    db.refresh(complaint)
    return complaint


@router.get("/orders/{order_id}/complaints", response_model=FeedbackPage[ComplaintRead])
def customer_complaints(order_id: ResourceId, response: Response, customer: Customer, db: Db,
                        offset: Offset = 0, limit: Limit = 25):
    order = owned_order(db, order_id, customer)
    response.headers["Cache-Control"] = "no-store"
    statement = select(CustomerComplaint).where(CustomerComplaint.order_id == order.id).order_by(
        CustomerComplaint.created_at.desc(), CustomerComplaint.id.desc(),
    )
    return list_page(db, statement, offset, limit)


@router.get("/admin/complaints", response_model=FeedbackPage[ComplaintRead], dependencies=[Depends(active_admin)])
def admin_complaints(response: Response, db: Db, status: ComplaintStatus | None = None,
                     offset: Offset = 0, limit: Limit = 25):
    response.headers["Cache-Control"] = "no-store"
    statement = select(CustomerComplaint).order_by(CustomerComplaint.created_at.desc(), CustomerComplaint.id.desc())
    if status is not None:
        statement = statement.where(CustomerComplaint.status == status)
    return list_page(db, statement, offset, limit)


@router.patch("/admin/complaints/{complaint_id}", response_model=ComplaintRead)
def update_complaint(
    complaint_id: ResourceId, body: ComplaintUpdate, admin: AdminId, db: Db, request_id: AuditRequestId,
):
    complaint = db.get(CustomerComplaint, complaint_id, with_for_update=True)
    if complaint is None:
        raise HTTPException(404, detail="Şikâyet bulunamadı.")
    if (complaint.status, complaint.resolution) == (body.status, body.resolution):
        return complaint
    if complaint.status in {"resolved", "rejected"}:
        raise HTTPException(409, detail="Şikâyet daha önce sonuçlandırılmış.")
    previous_status = complaint.status
    complaint.status = body.status
    complaint.resolution = body.resolution
    if body.status in {"resolved", "rejected"}:
        complaint.resolved_by = admin
    record_admin_action(
        db, actor_id=admin, action_type="complaint_status_changed", resource_type="customer_complaint",
        resource_id=complaint.id, summary="Şikâyet durumu güncellendi.",
        details={"previous_status": previous_status, "status": body.status}, request_id=request_id,
    )
    db.add(UserNotification(
        user_id=complaint.customer_id, order_id=complaint.order_id, notification_type="complaint",
        title="Şikâyet durumu güncellendi", message="Güncel durumu siparişin şikâyetleri bölümünden inceleyebilirsiniz.",
    ))
    db.commit()
    db.refresh(complaint)
    return complaint


def verify_notification_user(db: Session, user_id: int) -> None:
    try:
        require_active_user(db, user_id)
    except PermissionError as error:
        raise HTTPException(403, detail=str(error)) from error


@router.get("/notifications", response_model=FeedbackPage[NotificationRead])
def notifications(response: Response, user_id: UserId, db: Db, unread: bool = False,
                  offset: Offset = 0, limit: Limit = 25):
    verify_notification_user(db, user_id)
    response.headers["Cache-Control"] = "no-store"
    statement = select(UserNotification).where(UserNotification.user_id == user_id).order_by(
        UserNotification.created_at.desc(), UserNotification.id.desc(),
    )
    if unread:
        statement = statement.where(UserNotification.is_read.is_(False))
    return list_page(db, statement, offset, limit)


@router.put("/notifications/{notification_id}/read", response_model=NotificationRead)
def read_notification(notification_id: ResourceId, user_id: UserId, db: Db):
    verify_notification_user(db, user_id)
    notification = db.scalar(select(UserNotification).where(
        UserNotification.id == notification_id, UserNotification.user_id == user_id,
    ).with_for_update())
    if notification is None:
        raise HTTPException(404, detail="Bildirim bulunamadı.")
    if not notification.is_read:
        notification.is_read = True
        db.commit()
        db.refresh(notification)
    return notification
