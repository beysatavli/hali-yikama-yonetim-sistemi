from sqlalchemy import select
from sqlalchemy.orm import Session

from app.auth.vendor_access import require_vendor_role
from app.models.vendor import Vendor


STAFF_MANAGERS = {"vendor_owner", "vendor_manager"}
FLEET_MANAGERS = {"vendor_owner", "vendor_manager", "operations_staff"}


def resource_vendor(session: Session, user_id: int, vendor_id: int, allowed_roles, *, lock=False) -> Vendor:
    query = select(Vendor).where(Vendor.id == vendor_id).execution_options(populate_existing=True)
    vendor = session.scalar(query.with_for_update() if lock else query)
    if vendor is None:
        raise LookupError("Firma bulunamadı.")
    require_vendor_role(session, user_id, vendor_id, allowed_roles)
    return vendor
