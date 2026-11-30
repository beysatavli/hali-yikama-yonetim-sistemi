from datetime import datetime, timezone
from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, Path, Query, Request, Response
from fastapi.concurrency import run_in_threadpool
from sqlalchemy import select
from sqlalchemy.exc import DBAPIError, IntegrityError
from sqlalchemy.orm import Session, joinedload, selectinload
from starlette.datastructures import UploadFile

from app.auth.admin import active_admin
from app.auth.appointment_access import require_active_user
from app.auth.dependencies import get_current_user_id, require_role
from app.auth.vendor_resources import STAFF_MANAGERS, resource_vendor
from app.database import get_db
from app.enums.order_status import OrderStatus
from app.models.customer_feedback import (
    CustomerComplaint, UserNotification, VendorReview, VendorReviewModeration, VendorReviewRating, VendorReviewReply,
    VendorReviewReport, review_is_visible,
)
from app.models.vendor import Vendor
from app.routes.audit_request import AuditRequestId
from app.routes.private_uploads import PRIVATE_HEADERS, bounded_multipart
from app.schemas.customer_feedback import (
    AdminReviewRead, ComplaintCreate, ComplaintRead, ComplaintStatus, ComplaintUpdate, FeedbackPage, NotificationRead,
    ReviewCreate, ReviewModerationRead, ReviewModerationWrite, ReviewPhotoRead, ReviewRead, ReviewReplyRead, ReviewReplyWrite,
    ReviewReportCreate, ReviewReportRead, ReviewReportReceipt, ReviewReportStatus, ReviewReportUpdate, VendorReviewRead,
)
from app.services.admin_audit_service import record_admin_action
from app.services.order_policy_service import customer_order
from app.services.photo_storage import MAX_PHOTO_BYTES, PhotoStorage, PhotoUploadError
from app.services.review_photo_service import attach_review_photo, get_review_photo_storage, review_photo_content


router = APIRouter(prefix="/api", tags=["Customer feedback"])
Db = Annotated[Session, Depends(get_db)]
Customer = Annotated[dict, Depends(require_role("customer"))]
AdminId = Annotated[int, Depends(active_admin)]
UserId = Annotated[int, Depends(get_current_user_id)]
ResourceId = Annotated[int, Path(gt=0, le=2**63 - 1)]
Offset = Annotated[int, Query(ge=0, le=2**63 - 1)]
Limit = Annotated[int, Query(ge=1, le=100)]
ReviewPhotoStorage = Annotated[PhotoStorage, Depends(get_review_photo_storage)]
REVIEW_DETAILS = (selectinload(VendorReview.criterion_ratings), selectinload(VendorReview.photos))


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
    statement = select(VendorReview).options(*REVIEW_DETAILS).where(VendorReview.order_id == order.id)
    existing = db.scalar(statement)
    ratings = {item.criterion: item.rating for item in body.criterion_ratings}
    if existing:
        saved = {item.criterion: item.rating for item in existing.criterion_ratings}
        if (existing.rating, existing.review_text, saved) == (body.rating, body.review_text, ratings):
            return existing
        raise HTTPException(409, detail="Bu sipariş daha önce değerlendirildi.")
    review = VendorReview(
        order_id=order.id, customer_id=order.customer_id, vendor_id=order.vendor_id,
        rating=body.rating, review_text=body.review_text,
        criterion_ratings=[VendorReviewRating(criterion=criterion, rating=rating) for criterion, rating in ratings.items()],
    )
    db.add(review)
    db.commit()
    return db.scalar(statement)


def upload_order_review_photo(
    order_id: int, customer: dict, db: Session, file: UploadFile, storage: PhotoStorage,
) -> tuple[int, bool]:
    order = owned_order(db, order_id, customer)
    review = db.scalar(select(VendorReview).where(VendorReview.order_id == order.id).with_for_update())
    if review is None:
        raise HTTPException(404, detail="Bu siparişin değerlendirmesi bulunamadı.")
    require_review_vendor(db, review.vendor_id)
    moderation = db.get(VendorReviewModeration, review.id)
    if moderation is not None and moderation.hidden:
        raise HTTPException(409, detail="Gizlenmiş değerlendirmeye fotoğraf eklenemez.")
    return attach_review_photo(
        db, review, file.file.read(MAX_PHOTO_BYTES + 1), file.content_type, file.filename or "", storage,
    )


@router.post(
    "/orders/{order_id}/review/photos", response_model=ReviewPhotoRead, status_code=201,
    responses={200: {"model": ReviewPhotoRead}},
    openapi_extra={"requestBody": {"required": True, "content": {"multipart/form-data": {"schema": {
        "type": "object", "required": ["file"], "properties": {"file": {"type": "string", "format": "binary"}},
    }}}}},
)
async def upload_review_photo(
    order_id: ResourceId, request: Request, response: Response, customer: Customer, db: Db, storage: ReviewPhotoStorage,
):
    try:
        async with bounded_multipart(
            request, limit=MAX_PHOTO_BYTES + 64 * 1024, max_fields=0, label="Değerlendirme fotoğrafı",
        ) as bounded:
            file = (await bounded.form()).get("file")
            if not isinstance(file, UploadFile):
                raise HTTPException(422, detail="Fotoğraf file alanında gönderilmelidir.")
            photo_id, created = await run_in_threadpool(upload_order_review_photo, order_id, customer, db, file, storage)
    except PhotoUploadError as error:
        raise HTTPException(error.status_code, detail=str(error), headers=PRIVATE_HEADERS) from error
    except HTTPException as error:
        error.headers = {**(error.headers or {}), **PRIVATE_HEADERS}
        raise
    except IntegrityError as error:
        raise HTTPException(409, detail="Değerlendirme fotoğrafı kaydedilemedi.", headers=PRIVATE_HEADERS) from error
    except (DBAPIError, OSError) as error:
        raise HTTPException(503, detail="Değerlendirme fotoğrafı şu anda kaydedilemiyor.", headers=PRIVATE_HEADERS) from error
    if not created:
        response.status_code = 200
    response.headers.update(PRIVATE_HEADERS)
    return ReviewPhotoRead(id=photo_id)


def review_photo_response(photo_id: int, db: Session, storage: PhotoStorage, *, public: bool) -> Response:
    try:
        content, mime_type = review_photo_content(db, photo_id, storage, public=public)
    except FileNotFoundError as error:
        raise HTTPException(404, detail="Değerlendirme fotoğrafı bulunamadı.", headers=PRIVATE_HEADERS) from error
    except (DBAPIError, OSError) as error:
        raise HTTPException(503, detail="Değerlendirme fotoğrafı şu anda kullanılamıyor.", headers=PRIVATE_HEADERS) from error
    return Response(content, media_type=mime_type, headers={
        **PRIVATE_HEADERS, "X-Content-Type-Options": "nosniff",
    })


@router.get("/review-photos/{photo_id}/content", response_class=Response, responses={200: {"content": {"image/jpeg": {}}}})
def read_review_photo(photo_id: ResourceId, db: Db, storage: ReviewPhotoStorage):
    return review_photo_response(photo_id, db, storage, public=True)


@router.get(
    "/admin/review-photos/{photo_id}/content", response_class=Response, dependencies=[Depends(active_admin)],
    responses={200: {"content": {"image/jpeg": {}}}},
)
def read_admin_review_photo(photo_id: ResourceId, db: Db, storage: ReviewPhotoStorage):
    return review_photo_response(photo_id, db, storage, public=False)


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
def vendor_reviews(vendor_id: ResourceId, response: Response, db: Db, offset: Offset = 0, limit: Limit = 25):
    require_review_vendor(db, vendor_id)
    response.headers.update(PRIVATE_HEADERS)
    statement = select(VendorReview).options(*REVIEW_DETAILS, joinedload(VendorReview.reply)).where(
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
        *REVIEW_DETAILS, joinedload(VendorReview.reply), joinedload(VendorReview.moderation),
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
