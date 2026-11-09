"""Sahiplik (ownership) yardımcıları.

Rol kontrolü (`require_role`) "kim olduğunu" doğrular; bu yardımcılar ise
"bu kaynak gerçekten bu kullanıcıya mı ait?" sorusunu cevaplar. Başka bir
kullanıcının firmasına/halısına erişim engellenir.
"""

from fastapi import HTTPException
from sqlalchemy.orm import Session

from app.services.carpet_service import CarpetService
from app.services.vendor_service import VendorService


def get_active_vendor_id_for_user(session: Session, user_id: int) -> int:
    """Giriş yapmış firma kullanıcısının aktif firma kaydının id'sini döndürür."""
    vendor = VendorService.get_vendor_by_user_id(session, user_id)

    if vendor is None or vendor.status != "approved" or vendor.deleted_at is not None:
        raise HTTPException(
            status_code=403,
            detail="Aktif firma hesabı bulunamadı.",
        )

    return vendor.id


def get_owned_carpet_or_404(session: Session, carpet_id: int, customer_id: int):
    """Halı müşteriye aitse döndürür; yoksa veya başkasınınsa 404 verir."""
    carpet = CarpetService.get_carpet_by_id(session, carpet_id, customer_id)

    if carpet is None:
        raise HTTPException(status_code=404, detail="Halı bulunamadı.")

    return carpet
