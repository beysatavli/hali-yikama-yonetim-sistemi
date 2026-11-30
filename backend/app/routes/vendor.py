
from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, Path, Query, Response
from sqlalchemy import func, or_, select
from sqlalchemy.orm import Session

from app.auth.admin import active_admin
from app.auth.appointment_access import require_active_customer
from app.auth.dependencies import get_current_user_id, require_role
from app.auth.ownership import get_active_vendor_id_for_user, list_active_vendor_ids_for_user
from app.auth.vendor_resources import STAFF_MANAGERS, resource_vendor
from app.database import engine, get_db
from app.models.carpet_type import CarpetType
from app.models.location import District
from app.models.vendor import Vendor
from app.models.vendor_facility_location import VendorFacilityLocation
from app.repositories.vendor_repository import VendorRepository
from app.schemas.route_plan import Coordinates, RoutePlan, RoutePlanRequest
from app.schemas.vendor import VendorCreate, VendorMinimumOrderUpdate, VendorReview, VendorStatusUpdate, VendorUpdate
from app.schemas.vendor_comparison import VendorComparison, VendorComparisonQuery
from app.schemas.vendor_discovery import AddressVendorRecommendations, FacilityLocation, VendorRecommendations, VendorSearch
from app.routes.audit_request import AuditRequestId
from app.routes.private_uploads import PRIVATE_HEADERS
from app.routes.vendor_resource_errors import vendor_resource_errors
from app.services.road_matrix_service import RoutingError
from app.services.address_service import AddressService
from app.services.campaign_service import featured_campaign_exists
from app.services.route_plan_service import plan_route
from app.services.subscription_usage_service import sponsored_subscription_exists
from app.services.vendor_comparison_service import compare_vendors
from app.services.vendor_discovery_service import ServiceAreaService, VendorDiscoveryService, serialize_area, vendor_review_stats
from app.services.vendor_service import VendorService


router = APIRouter(
    prefix="/api/vendors",
    tags=["Vendors"]
)


def serialize_vendor(vendor):
    return {
        "id": vendor.id,
        "owner_user_id": vendor.owner_user_id,
        "company_name": vendor.company_name,
        "description": vendor.description,
        "phone_number": vendor.phone_number,
        "email": vendor.email,
        "logo_url": vendor.logo_url,
        "minimum_order_amount": float(vendor.minimum_order_amount),
        "estimated_service_days": vendor.estimated_service_days,
        "commission_rate": float(vendor.commission_rate),
        "status": vendor.status,
    }


def serialize_public_vendor(vendor, average, review_count, is_featured):
    return {**serialize_vendor(vendor), "average_rating": round(float(average), 2) if average is not None else None,
            "review_count": review_count, "is_featured": is_featured}


def public_vendor_query():
    reviews = vendor_review_stats()
    return (
        select(Vendor, reviews.c.average_rating, func.coalesce(reviews.c.review_count, 0), featured_vendor())
        .outerjoin(reviews, reviews.c.vendor_id == Vendor.id)
        .where(Vendor.status == "approved", Vendor.deleted_at.is_(None))
    )


def featured_vendor():
    return or_(featured_campaign_exists(), sponsored_subscription_exists())


@router.get("/")
def get_vendors(session: Session = Depends(get_db)):
    return [serialize_public_vendor(*row) for row in session.execute(public_vendor_query())]


# Not: "/me" yolu, "/{vendor_id}" yolundan ÖNCE tanımlanmalı; aksi halde
# "me" bir vendor_id olarak yorumlanıp 422 döner.
@router.get("/me")
def get_my_vendor(
    user: dict = Depends(require_role("vendor")),
    session: Session = Depends(get_db),
):
    owned_vendor = VendorService.get_vendor_by_user_id(session, user["user_id"])
    if owned_vendor is not None and owned_vendor.deleted_at is None:
        return serialize_vendor(owned_vendor)

    try:
        vendor_id = get_active_vendor_id_for_user(session, user["user_id"])
    except HTTPException as error:
        if error.status_code == 409:
            raise
        raise HTTPException(status_code=404, detail="Firma profili bulunamadı.") from error
    vendor = VendorService.get_vendor_by_id(session, vendor_id)

    return serialize_vendor(vendor)


@router.get("/admin")
def get_admin_vendors(
    _: int = Depends(active_admin),
    session: Session = Depends(get_db),
):
    return [serialize_vendor(vendor) for vendor in VendorService.get_all_vendors(session)
            if vendor.deleted_at is None]


@router.get("/accessible")
def get_accessible_vendors(
    user: dict = Depends(require_role("vendor_staff")),
    session: Session = Depends(get_db),
):
    roles = STAFF_MANAGERS | {"operations_staff", "quality_control"}
    vendor_ids = list_active_vendor_ids_for_user(session, user["user_id"], roles)
    vendors = session.scalars(select(Vendor).where(Vendor.id.in_(vendor_ids)).order_by(Vendor.company_name, Vendor.id))
    return [serialize_vendor(vendor) for vendor in vendors]


@router.get("/search")
def search_vendors(filters: Annotated[VendorSearch, Query()], session: Session = Depends(get_db)):
    return discovery_page(session, filters)


@router.get("/recommendations")
def recommend_vendors(
    filters: Annotated[VendorRecommendations, Query()], response: Response, session: Session = Depends(get_db),
):
    response.headers["Cache-Control"] = "no-store"
    return discovery_page(session, VendorSearch(**filters.model_dump()), recommend=True)


@router.post("/recommendations")
def recommend_vendors_for_address(
    data: AddressVendorRecommendations, response: Response, user: Annotated[dict, Depends(require_role("customer"))],
    session: Annotated[Session, Depends(get_db)],
):
    response.headers.update(PRIVATE_HEADERS)
    with vendor_resource_errors(session):
        customer_id = user["user_id"]
        require_active_customer(session, customer_id)
        address = AddressService.get_address(session, customer_id, data.address_id)
        if data.district_id not in (None, address.district_id) or data.city_id not in (None, address.district.city_id):
            raise HTTPException(422, detail="Seçilen adres ile il ve ilçe eşleşmiyor.", headers=PRIVATE_HEADERS)
        filters = VendorSearch(
            **data.model_dump(exclude={"address_id", "district_id"}), district_id=address.district_id,
        )
        origin = None
        if address.latitude is not None and address.longitude is not None:
            origin = Coordinates(latitude=address.latitude, longitude=address.longitude)
        return discovery_page(session, filters, recommend=True, origin=origin)


@router.get("/compare", response_model=VendorComparison)
def compare_selected_vendors(
    filters: Annotated[VendorComparisonQuery, Query()], response: Response, session: Session = Depends(get_db),
):
    if session.get(District, filters.district_id) is None:
        raise HTTPException(404, detail="İlçe bulunamadı.")
    carpet_type = session.get(CarpetType, filters.carpet_type_id)
    if carpet_type is None or not carpet_type.is_active:
        raise HTTPException(404, detail="Aktif halı türü bulunamadı.")
    response.headers["Cache-Control"] = "no-store"
    return compare_vendors(session, filters)


def discovery_page(session: Session, filters: VendorSearch, *, recommend: bool = False, origin: Coordinates | None = None):
    rows, areas, has_more = VendorDiscoveryService.search(session, filters, recommend=recommend, origin=origin)
    featured_ids = set(session.scalars(select(Vendor.id).where(
        Vendor.id.in_(areas), featured_vendor(),
    ))) if areas else set()
    items = []
    for vendor, price, next_pickup, average, review_count, *recommendation in rows:
        item = {
            **serialize_public_vendor(vendor, average, review_count, vendor.id in featured_ids),
            "price_per_sqm": float(price) if price is not None else None,
            "next_available_pickup": next_pickup,
            "service_areas": [serialize_area(*area) for area in areas[vendor.id]],
        }
        if recommendation:
            capacity, distance, score = recommendation
            item.update(
                remaining_pickup_capacity_7d=capacity,
                distance_km=round(float(distance), 1) if distance is not None else None,
                recommendation_score=round(float(score), 1),
            )
        items.append(item)
    return {"items": items, "offset": filters.offset, "limit": filters.limit, "has_more": has_more}


FacilityVendorId = Annotated[int, Path(gt=0, le=2**63 - 1)]


@router.get("/{vendor_id}/facility-location", response_model=FacilityLocation | None)
def get_facility_location(
    vendor_id: FacilityVendorId, response: Response, user_id: Annotated[int, Depends(get_current_user_id)],
    session: Annotated[Session, Depends(get_db)],
):
    with vendor_resource_errors(session):
        resource_vendor(session, user_id, vendor_id, STAFF_MANAGERS)
        response.headers.update(PRIVATE_HEADERS)
        return session.get(VendorFacilityLocation, vendor_id)


@router.put("/{vendor_id}/facility-location", response_model=FacilityLocation | None)
def put_facility_location(
    vendor_id: FacilityVendorId, data: FacilityLocation, response: Response,
    user_id: Annotated[int, Depends(get_current_user_id)], session: Annotated[Session, Depends(get_db)],
):
    with vendor_resource_errors(session):
        resource_vendor(session, user_id, vendor_id, STAFF_MANAGERS, lock=True)
        location = session.get(VendorFacilityLocation, vendor_id)
        if data.latitude is None:
            if location is not None:
                session.delete(location)
        elif location is None:
            session.add(VendorFacilityLocation(vendor_id=vendor_id, **data.model_dump()))
        else:
            location.latitude, location.longitude = data.latitude, data.longitude
        session.commit()
        response.headers.update(PRIVATE_HEADERS)
        return None if data.latitude is None else data


@router.post("/{vendor_id}/route-plan", response_model=RoutePlan)
def preview_route_plan(
    vendor_id: Annotated[int, Path(gt=0, le=2**63 - 1)],
    data: RoutePlanRequest,
    response: Response,
    user_id: Annotated[int, Depends(get_current_user_id)],
    session: Annotated[Session, Depends(get_db)],
):
    response.headers["Cache-Control"] = "no-store"
    try:
        with vendor_resource_errors(session):
            return plan_route(session, user_id, vendor_id, data)
    except RoutingError as error:
        raise HTTPException(error.status_code, detail=str(error), headers={"Cache-Control": "no-store"}) from error


@router.get("/{vendor_id}/service-areas")
def get_public_service_areas(vendor_id: int, offset: int = Query(0, ge=0),
                             limit: int = Query(100, ge=1, le=200), session: Session = Depends(get_db)):
    with vendor_resource_errors(session):
        return ServiceAreaService.list_areas(session, vendor_id, offset=offset, limit=limit)


@router.get("/{vendor_id}")
def get_vendor(vendor_id: int, session: Session = Depends(get_db)):
    row = session.execute(public_vendor_query().where(Vendor.id == vendor_id)).one_or_none()
    if row is None:
        raise HTTPException(status_code=404, detail="Firma bulunamadı.")
    return serialize_public_vendor(*row)


@router.post("/", status_code=201)
def create_vendor(
    vendor_data: VendorCreate,
    user: dict = Depends(require_role("vendor_owner")),
):
    with Session(engine) as session:
        vendor = VendorService.create_vendor(
            session,
            user["user_id"],
            vendor_data.company_name,
            vendor_data.description,
            vendor_data.phone_number,
            vendor_data.email,
            vendor_data.logo_url,
        )

        return serialize_vendor(vendor)


@router.post("/me/submit")
def submit_vendor_application(
    user: dict = Depends(require_role("vendor_owner")),
    session: Session = Depends(get_db),
):
    try:
        return serialize_vendor(
            VendorService.submit_application(session, user["user_id"])
        )
    except ValueError as error:
        raise HTTPException(status_code=409, detail=str(error))


@router.patch("/{vendor_id}/review")
def review_vendor_application(
    vendor_id: int,
    review: VendorReview,
    request_id: AuditRequestId,
    reviewer_id: int = Depends(active_admin),
    session: Session = Depends(get_db),
):
    try:
        return serialize_vendor(
            VendorService.review_application(
                session, vendor_id, reviewer_id, review.status, review.review_note, request_id=request_id,
            )
        )
    except ValueError as error:
        status_code = 404 if str(error) == "Firma bulunamadı." else 409
        raise HTTPException(status_code=status_code, detail=str(error))


@router.patch("/{vendor_id}/status")
def update_vendor_status(
    vendor_id: Annotated[int, Path(ge=1, le=2**63 - 1)],
    changes: VendorStatusUpdate,
    request_id: AuditRequestId,
    admin_id: int = Depends(active_admin),
    session: Session = Depends(get_db),
):
    with vendor_resource_errors(session):
        return serialize_vendor(VendorService.update_operating_status(
            session, vendor_id, admin_id, changes.status, changes.reason, request_id=request_id,
        ))


@router.patch("/{vendor_id}/profile")
def update_vendor_profile(
    vendor_id: int,
    changes: VendorUpdate,
    user_id: int = Depends(get_current_user_id),
    session: Session = Depends(get_db),
):
    with vendor_resource_errors(session):
        vendor = resource_vendor(session, user_id, vendor_id, STAFF_MANAGERS, lock=True)
        for field, value in changes.model_dump(exclude_unset=True).items():
            setattr(vendor, field, value)
        return serialize_vendor(VendorRepository.update(session, vendor))


@router.patch("/{vendor_id}/minimum-order")
def update_minimum_order(
    vendor_id: int,
    changes: VendorMinimumOrderUpdate,
    user_id: int = Depends(get_current_user_id),
    session: Session = Depends(get_db),
):
    with vendor_resource_errors(session):
        vendor = resource_vendor(session, user_id, vendor_id, STAFF_MANAGERS, lock=True)
        vendor.minimum_order_amount = changes.minimum_order_amount
        return serialize_vendor(VendorRepository.update(session, vendor))
