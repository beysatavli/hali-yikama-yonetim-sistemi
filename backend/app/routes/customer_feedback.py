from datetime import datetime, timezone
from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, Path, Query, Response
from sqlalchemy import select
from sqlalchemy.orm import Session, joinedload

from app.auth.admin import active_admin
from app.auth.appointment_access import require_active_user
from app.auth.dependencies import get_current_user_id, require_role
from app.auth.vendor_resources import STAFF_MANAGERS, resource_vendor
from app.database import get_db
from app.enums.order_status import OrderStatus
from app.models.customer_feedback import (
    CustomerComplaint, UserNotification, VendorReview, VendorReviewModeration, VendorReviewReply, VendorReviewReport,
    review_is_visible,
)
from app.models.vendor import Vendor
from app.routes.audit_request import AuditRequestId
from app.schemas.customer_feedback import (
    AdminReviewRead, ComplaintCreate, ComplaintRead, ComplaintStatus, ComplaintUpdate, FeedbackPage, NotificationRead,
    ReviewCreate, ReviewModerationRead, ReviewModerationWrite, ReviewRead, ReviewReplyRead, ReviewReplyWrite,
    ReviewReportCreate, ReviewReportRead, ReviewReportReceipt, ReviewReportStatus, ReviewReportUpdate, VendorReviewRead,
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


def require_review_vendor(db: Session, vendor_id: int) -> None:
    vendor = db.get(Vendor, vendor_id)
    if vendor is None or vendor.status != "approved" or vendor.deleted_at is not None:
        raise HTTPException(404, detail="Firma bulunamadı.")


def lock_review(db: Session, review_id: int, vendor_id: int | None = None) -> VendorReview:
    statement = select(VendorReview).where(VendorReview.id == review_id)
    if vendor_id is not None:
        statement = statement.where(VendorReview.vendor_id == vendor_id)
    review = db.scalar(statement.with_for_update())
    if review is None:
        raise HTTPException(404, detail="Değerlendirme bulunamadı.")
    return review


@router.get("/vendors/{vendor_id}/reviews", response_model=FeedbackPage[VendorReviewRead])
def vendor_reviews(vendor_id: ResourceId, db: Db, offset: Offset = 0, limit: Limit = 25):
    require_review_vendor(db, vendor_id)
    statement = select(VendorReview).options(joinedload(VendorReview.reply)).where(
        VendorReview.vendor_id == vendor_id, review_is_visible(),
    ).order_by(VendorReview.created_at.desc(), VendorReview.id.desc())
    return list_page(db, statement, offset, limit)


@router.put("/vendors/{vendor_id}/reviews/{review_id}/reply", response_model=ReviewReplyRead)
def write_review_reply(vendor_id: ResourceId, review_id: ResourceId, body: ReviewReplyWrite, user_id: UserId, db: Db):
    try:
        resource_vendor(db, user_id, vendor_id, STAFF_MANAGERS, lock=True)
    except LookupError as error:
        raise HTTPException(404, detail=str(error)) from error
    except PermissionError as error:
        raise HTTPException(403, detail=str(error)) from error
    lock_review(db, review_id, vendor_id)
    reply = db.get(VendorReviewReply, review_id)
    if reply is not None and reply.body == body.body:
        return reply
    if reply is None:
        reply = VendorReviewReply(review_id=review_id, author_user_id=user_id, body=body.body)
        db.add(reply)
    else:
        reply.body = body.body
        reply.author_user_id = user_id
        reply.updated_at = datetime.now(timezone.utc)
    db.commit()
    db.refresh(reply)
    return reply


@router.post("/vendors/{vendor_id}/reviews/{review_id}/reports", response_model=ReviewReportReceipt, status_code=201)
def report_review(vendor_id: ResourceId, review_id: ResourceId, body: ReviewReportCreate, user_id: UserId, db: Db):
    verify_feedback_user(db, user_id)
    require_review_vendor(db, vendor_id)
    lock_review(db, review_id, vendor_id)
    report = db.scalar(select(VendorReviewReport).where(
        VendorReviewReport.review_id == review_id, VendorReviewReport.reporter_user_id == user_id,
    ))
    if report is not None:
        if report.reason == body.reason:
            return report
        raise HTTPException(409, detail="Bu değerlendirme için daha önce bildirim gönderdiniz.")
    moderation = db.get(VendorReviewModeration, review_id)
    if moderation is not None and moderation.hidden:
        raise HTTPException(404, detail="Değerlendirme bulunamadı.")
    report = VendorReviewReport(review_id=review_id, reporter_user_id=user_id, reason=body.reason)
    db.add(report)
    db.commit()
    db.refresh(report)
    return report


@router.get("/admin/reviews", response_model=FeedbackPage[AdminReviewRead], dependencies=[Depends(active_admin)])
def admin_reviews(response: Response, db: Db, hidden: bool | None = None, offset: Offset = 0, limit: Limit = 25):
    response.headers["Cache-Control"] = "no-store"
    statement = select(VendorReview).options(
        joinedload(VendorReview.reply), joinedload(VendorReview.moderation),
    ).order_by(VendorReview.created_at.desc(), VendorReview.id.desc())
    if hidden is not None:
        statement = statement.where(~review_is_visible() if hidden else review_is_visible())
    return list_page(db, statement, offset, limit)


@router.patch("/admin/reviews/{review_id}/moderation", response_model=ReviewModerationRead)
def moderate_review(review_id: ResourceId, body: ReviewModerationWrite, admin: AdminId, db: Db,
                    request_id: AuditRequestId):
    lock_review(db, review_id)
    moderation = db.get(VendorReviewModeration, review_id)
    previous_hidden = moderation.hidden if moderation is not None else False
    if moderation is not None and (moderation.hidden, moderation.reason) == (body.hidden, body.reason):
        return moderation
    if moderation is None:
        moderation = VendorReviewModeration(review_id=review_id)
        db.add(moderation)
    moderation.hidden = body.hidden
    moderation.reason = body.reason
    moderation.moderated_by = admin
    moderation.moderated_at = datetime.now(timezone.utc)
    record_admin_action(
        db, actor_id=admin, action_type="review_moderated", resource_type="vendor_review",
        resource_id=review_id, summary="Değerlendirme moderasyonu güncellendi.",
        details={"previous_hidden": previous_hidden, "hidden": body.hidden}, request_id=request_id,
    )
    db.commit()
    db.refresh(moderation)
    return moderation


@router.get("/admin/review-reports", response_model=FeedbackPage[ReviewReportRead], dependencies=[Depends(active_admin)])
def admin_review_reports(response: Response, db: Db, status: ReviewReportStatus | None = None,
                         review_id: Annotated[int | None, Query(gt=0, le=2**63 - 1)] = None,
                         offset: Offset = 0, limit: Limit = 25):
    response.headers["Cache-Control"] = "no-store"
    statement = select(VendorReviewReport).order_by(VendorReviewReport.id.desc())
    if status is not None:
        statement = statement.where(VendorReviewReport.status == status)
    if review_id is not None:
        statement = statement.where(VendorReviewReport.review_id == review_id)
    return list_page(db, statement, offset, limit)


@router.patch("/admin/review-reports/{report_id}", response_model=ReviewReportRead)
def resolve_review_report(report_id: ResourceId, body: ReviewReportUpdate, admin: AdminId, db: Db,
                          request_id: AuditRequestId):
    report = db.get(VendorReviewReport, report_id, with_for_update=True)
    if report is None:
        raise HTTPException(404, detail="Değerlendirme bildirimi bulunamadı.")
    if (report.status, report.resolution) == (body.status, body.resolution):
        return report
    if report.status != "pending":
        raise HTTPException(409, detail="Bu bildirim daha önce sonuçlandırıldı.")
    report.status = body.status
    report.resolution = body.resolution
    report.resolved_by = admin
    report.resolved_at = datetime.now(timezone.utc)
    record_admin_action(
        db, actor_id=admin, action_type="review_report_closed", resource_type="vendor_review_report",
        resource_id=report_id, summary="Değerlendirme bildirimi sonuçlandırıldı.",
        details={"review_id": report.review_id, "status": body.status}, request_id=request_id,
    )
    db.commit()
    db.refresh(report)
    return report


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


def verify_feedback_user(db: Session, user_id: int) -> None:
    try:
        require_active_user(db, user_id)
    except PermissionError as error:
        raise HTTPException(403, detail=str(error)) from error


@router.get("/notifications", response_model=FeedbackPage[NotificationRead])
def notifications(response: Response, user_id: UserId, db: Db, unread: bool = False,
                  offset: Offset = 0, limit: Limit = 25):
    verify_feedback_user(db, user_id)
    response.headers["Cache-Control"] = "no-store"
    statement = select(UserNotification).where(UserNotification.user_id == user_id).order_by(
        UserNotification.created_at.desc(), UserNotification.id.desc(),
    )
    if unread:
        statement = statement.where(UserNotification.is_read.is_(False))
    return list_page(db, statement, offset, limit)


@router.put("/notifications/{notification_id}/read", response_model=NotificationRead)
def read_notification(notification_id: ResourceId, user_id: UserId, db: Db):
    verify_feedback_user(db, user_id)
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
