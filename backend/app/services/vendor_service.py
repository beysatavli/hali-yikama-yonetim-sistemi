from uuid import UUID

from sqlalchemy.orm import Session
from sqlalchemy import func, select

from app.models.vendor import Vendor
from app.repositories.vendor_repository import VendorRepository
from app.services.admin_audit_service import record_admin_action


class VendorService:

    @staticmethod
    def get_all_vendors(session: Session):
        return VendorRepository.get_all(session)

    @staticmethod
    def get_vendor_by_id(session: Session, vendor_id: int):
        return VendorRepository.get_by_id(session, vendor_id)

    @staticmethod
    def get_vendor_by_user_id(session: Session, user_id: int):
        return VendorRepository.get_by_user_id(session, user_id)

    @staticmethod
    def create_vendor(
        session: Session,
        user_id: int,
        company_name: str,
        description: str | None,
        phone_number: str,
        email: str | None,
        logo_url: str | None,
    ):
        vendor = Vendor(
            owner_user_id=user_id,
            company_name=company_name,
            description=description,
            phone_number=phone_number,
            email=email,
            logo_url=logo_url,
        )

        return VendorRepository.create(session, vendor)

    @staticmethod
    def submit_application(session: Session, user_id: int):
        vendor = VendorRepository.get_by_user_id(session, user_id)
        if vendor is None:
            raise ValueError("Firma profili bulunamadı.")
        if vendor.status not in {"draft", "rejected"}:
            raise ValueError("Bu firma başvurusu yeniden gönderilemez.")
        vendor.status = "pending"
        vendor.submitted_at = func.now()
        vendor.reviewed_at = None
        vendor.reviewed_by = None
        vendor.review_note = None
        return VendorRepository.update(session, vendor)

    @staticmethod
    def update_operating_status(
        session: Session, vendor_id: int, admin_id: int, status: str, reason: str, *, request_id: UUID | None = None,
    ):
        vendor = session.scalar(
            select(Vendor).where(Vendor.id == vendor_id, Vendor.deleted_at.is_(None)).with_for_update()
        )
        if vendor is None:
            raise LookupError("Firma bulunamadı.")
        previous_status = vendor.status
        if previous_status not in {"approved", "suspended"}:
            raise ValueError("Yalnızca onaylanmış veya askıya alınmış bir firmanın durumu değiştirilebilir.")
        if previous_status == status:
            return vendor
        vendor.status = status
        record_admin_action(
            session, actor_id=admin_id, action_type="vendor_operating_status_changed",
            resource_type="vendor", resource_id=vendor.id, summary="Firmanın çalışma durumu değiştirildi.",
            details={"previous_status": previous_status, "status": status, "reason": reason}, request_id=request_id,
        )
        return VendorRepository.update(session, vendor)

    @staticmethod
    def review_application(
        session: Session, vendor_id: int, reviewer_id: int, status: str, note: str | None,
        *, request_id: UUID | None = None,
    ):
        vendor = session.scalar(select(Vendor).where(Vendor.id == vendor_id).with_for_update())
        if vendor is None or vendor.deleted_at is not None:
            raise ValueError("Firma bulunamadı.")
        if vendor.status != "pending":
            raise ValueError("Yalnızca incelemedeki başvurular değerlendirilebilir.")
        vendor.status = status
        vendor.reviewed_at = func.now()
        vendor.reviewed_by = reviewer_id
        vendor.review_note = note
        record_admin_action(
            session, actor_id=reviewer_id, action_type="vendor_application_reviewed",
            resource_type="vendor", resource_id=vendor.id, summary="Firma başvurusu incelendi.",
            details={"previous_status": "pending", "status": status}, request_id=request_id,
        )
        return VendorRepository.update(session, vendor)
