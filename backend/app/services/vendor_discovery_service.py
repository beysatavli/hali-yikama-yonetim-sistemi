from datetime import datetime, timedelta, timezone
from decimal import Decimal
from math import radians

from sqlalchemy import case, func, null, select
from sqlalchemy.orm import Session

from app.auth.vendor_resources import FLEET_MANAGERS, STAFF_MANAGERS, resource_vendor
from app.models.carpet_type import CarpetType
from app.models.customer_feedback import VendorReview, review_is_visible
from app.models.location import City, District
from app.models.user import User
from app.models.vendor import Vendor
from app.models.vendor_facility_location import VendorFacilityLocation
from app.models.vendor_service import VendorServiceModel
from app.models.vendor_service_area import VendorServiceArea
from app.models.vendor_time_slot import VendorTimeSlot
from app.schemas.vendor_discovery import VendorSearch
from app.schemas.route_plan import Coordinates
from app.services.time_slot_service import slot_occupancy


MAX_MONEY = Decimal("9999999999.99")
FEES = ("pickup_fee", "delivery_fee", "return_fee")
CAPACITY_DAYS = 7


def open_pickups(filters: VendorSearch, now: datetime):
    counts = slot_occupancy()
    remaining = VendorTimeSlot.max_appointments - func.coalesce(counts.c.occupied, 0)
    query = select(
        VendorTimeSlot.vendor_id.label("vendor_id"),
        func.min(VendorTimeSlot.starts_at).label("next_pickup"),
        func.sum(remaining).filter(VendorTimeSlot.starts_at < now + timedelta(days=CAPACITY_DAYS)).label("capacity"),
    ).outerjoin(counts, counts.c.time_slot_id == VendorTimeSlot.id).where(
        VendorTimeSlot.slot_type == "pickup", VendorTimeSlot.is_active.is_(True),
        VendorTimeSlot.starts_at > now, remaining > 0,
    )
    if filters.pickup_from is not None:
        query = query.where(VendorTimeSlot.starts_at >= filters.pickup_from, VendorTimeSlot.ends_at <= filters.pickup_until)
    return query.group_by(VendorTimeSlot.vendor_id).subquery()


def facility_distance_km(origin: Coordinates):
    origin_lat, origin_lon = radians(origin.latitude), radians(origin.longitude)
    facility_lat = func.radians(VendorFacilityLocation.latitude)
    facility_lon = func.radians(VendorFacilityLocation.longitude)
    haversine = (
        func.power(func.sin((facility_lat - origin_lat) / 2), 2)
        + func.cos(origin_lat) * func.cos(facility_lat) * func.power(func.sin((facility_lon - origin_lon) / 2), 2)
    )
    distance = 2 * 6371.0088 * func.asin(func.sqrt(func.least(1, func.greatest(0, haversine))))
    return case((VendorFacilityLocation.vendor_id.is_not(None), distance))


def rank_points(value, *, descending: bool = False):
    ordering = value.desc() if descending else value.asc()
    return case((value.is_not(None), 1 - func.percent_rank().over(order_by=ordering.nulls_last())), else_=0)


def recommendation_score(price, reviews, next_pickup, capacity, distance, *, with_distance: bool):
    count = func.coalesce(reviews.c.review_count, 0)
    # Five neutral reviews limit the influence of very small samples.
    adjusted_rating = (func.coalesce(reviews.c.average_rating, 3) * count + 15) / (count + 5)
    points = (
        25 * adjusted_rating / 5 + 20 * rank_points(func.coalesce(price, Vendor.minimum_order_amount))
        + 15 * rank_points(next_pickup) + 15 * rank_points(func.nullif(capacity, 0), descending=True)
        + 10 * rank_points(Vendor.estimated_service_days)
    )
    if with_distance:
        return points + 15 * rank_points(distance)
    return points * (100 / 85)


def visible_vendor_conditions():
    return (
        Vendor.status == "approved", Vendor.deleted_at.is_(None),
        User.is_active.is_(True), User.deleted_at.is_(None),
        Vendor.minimum_order_amount >= 0, Vendor.minimum_order_amount <= MAX_MONEY,
        Vendor.commission_rate >= 0, Vendor.commission_rate <= 100,
    )


def vendor_review_stats():
    return (
        select(VendorReview.vendor_id, func.avg(VendorReview.rating).label("average_rating"),
               func.count().label("review_count"))
        .where(review_is_visible()).group_by(VendorReview.vendor_id).subquery()
    )


def valid_area_conditions():
    return tuple(condition for field in FEES for condition in (
        getattr(VendorServiceArea, field) >= 0, getattr(VendorServiceArea, field) <= MAX_MONEY,
    ))


def area_query(*, public=False, city_id=None, district_id=None):
    query = select(VendorServiceArea, District, City).join(
        District, District.id == VendorServiceArea.district_id,
    ).join(City, City.id == District.city_id)
    if public:
        query = query.where(VendorServiceArea.is_active.is_(True), *valid_area_conditions())
    if city_id is not None:
        query = query.where(City.id == city_id)
    if district_id is not None:
        query = query.where(District.id == district_id)
    return query


def serialize_area(area, district, city):
    # Eski SQL kayıtlarında NUMERIC NaN varsa JSON'a bozuk tutar taşımayın.
    # Yetkili kullanıcı PUT ile bütün ücretleri düzeltebilir.
    if any(not getattr(area, field).is_finite() or not 0 <= getattr(area, field) <= MAX_MONEY for field in FEES):
        raise ValueError("Hizmet bölgesi ücretleri geçersiz; PUT ile ücretleri düzeltin.")
    return {
        "id": area.id, "vendor_id": area.vendor_id, "district_id": district.id,
        "city_id": city.id, "city_name": city.name, "district_name": district.name,
        **{field: float(getattr(area, field)) for field in FEES},
        "is_active": area.is_active, "created_at": area.created_at, "updated_at": area.updated_at,
    }


class ServiceAreaService:
    @staticmethod
    def list_areas(session: Session, vendor_id: int, *, user_id=None, offset=0, limit=100):
        if user_id is None:
            vendor = session.scalar(select(Vendor.id).join(User, User.id == Vendor.owner_user_id).where(
                Vendor.id == vendor_id, *visible_vendor_conditions(),
            ))
            if vendor is None:
                raise LookupError("Firma bulunamadı.")
        else:
            resource_vendor(session, user_id, vendor_id, FLEET_MANAGERS)
        rows = session.execute(area_query(public=user_id is None).where(
            VendorServiceArea.vendor_id == vendor_id,
        ).order_by(City.name, District.name, VendorServiceArea.id).offset(offset).limit(limit))
        return [serialize_area(*row) for row in rows]

    @staticmethod
    def put_area(session: Session, user_id: int, vendor_id: int, district_id: int, data: dict):
        # Firma kilidi aynı firma/ilçe için eşzamanlı ilk kayıtları da sıralar.
        resource_vendor(session, user_id, vendor_id, STAFF_MANAGERS, lock=True)
        if session.get(District, district_id) is None:
            raise LookupError("İlçe bulunamadı.")
        area = session.scalar(select(VendorServiceArea).where(
            VendorServiceArea.vendor_id == vendor_id, VendorServiceArea.district_id == district_id,
        ).execution_options(populate_existing=True))
        if area is None:
            area = VendorServiceArea(vendor_id=vendor_id, district_id=district_id, **data)
            session.add(area)
        else:
            for key, value in data.items():
                setattr(area, key, value)
            area.updated_at = datetime.now(timezone.utc)
        session.commit()
        return serialize_area(*session.execute(area_query().where(VendorServiceArea.id == area.id)).one())

    @staticmethod
    def _lock_managed_area(session: Session, user_id: int, area_id: int) -> VendorServiceArea:
        vendor_id = session.scalar(select(VendorServiceArea.vendor_id).where(VendorServiceArea.id == area_id))
        if vendor_id is None:
            raise LookupError("Hizmet bölgesi bulunamadı.")
        resource_vendor(session, user_id, vendor_id, STAFF_MANAGERS, lock=True)
        area = session.scalar(select(VendorServiceArea).where(VendorServiceArea.id == area_id).execution_options(
            populate_existing=True,
        ).with_for_update())
        if area is None:
            raise LookupError("Hizmet bölgesi bulunamadı.")
        return area

    @staticmethod
    def patch_area(session: Session, user_id: int, area_id: int, data: dict):
        area = ServiceAreaService._lock_managed_area(session, user_id, area_id)
        # Kısmi değişiklik eski geçersiz bir ücreti gizleyemez.
        values = {field: data.get(field, getattr(area, field)) for field in FEES}
        if any(not value.is_finite() or not 0 <= value <= MAX_MONEY for value in values.values()):
            raise ValueError("Hizmet bölgesi ücretleri geçersiz; PUT ile ücretleri düzeltin.")
        for key, value in data.items():
            setattr(area, key, value)
        area.updated_at = datetime.now(timezone.utc)
        session.commit()
        return serialize_area(*session.execute(area_query().where(VendorServiceArea.id == area.id)).one())

    @staticmethod
    def delete_area(session: Session, user_id: int, area_id: int):
        area = ServiceAreaService._lock_managed_area(session, user_id, area_id)
        session.delete(area)
        session.commit()


class VendorDiscoveryService:
    @staticmethod
    def search(
        session: Session, filters: VendorSearch, *, recommend: bool = False, vendor_ids: list[int] | None = None,
        origin: Coordinates | None = None,
    ):
        price = null()
        if filters.carpet_type_id is not None:
            price = select(VendorServiceModel.price_per_sqm).join(
                CarpetType, CarpetType.id == VendorServiceModel.carpet_type_id,
            ).where(
                VendorServiceModel.vendor_id == Vendor.id,
                VendorServiceModel.carpet_type_id == filters.carpet_type_id,
                VendorServiceModel.is_active.is_(True), CarpetType.is_active.is_(True),
                VendorServiceModel.price_per_sqm >= 0, VendorServiceModel.price_per_sqm <= MAX_MONEY,
            ).correlate(Vendor).scalar_subquery()
        availability = open_pickups(filters, datetime.now(timezone.utc))
        next_pickup = availability.c.next_pickup
        reviews = vendor_review_stats()
        query = (
            select(Vendor, price.label("price_per_sqm"), next_pickup.label("next_available_pickup"),
                   reviews.c.average_rating, func.coalesce(reviews.c.review_count, 0))
            .join(User, User.id == Vendor.owner_user_id)
            .outerjoin(availability, availability.c.vendor_id == Vendor.id)
            .outerjoin(reviews, reviews.c.vendor_id == Vendor.id)
            .where(*visible_vendor_conditions())
        )
        if vendor_ids is not None:
            query = query.where(Vendor.id.in_(vendor_ids))
        if filters.q and filters.q.strip():
            query = query.where(Vendor.company_name.icontains(filters.q.strip(), autoescape=True))
        # Her sonuçta en az bir geçerli, aktif hizmet bölgesi bulunmalı.
        areas = area_query(public=True, city_id=filters.city_id, district_id=filters.district_id)
        query = query.where(areas.where(VendorServiceArea.vendor_id == Vendor.id).exists())
        if filters.carpet_type_id is not None:
            query = query.where(price.is_not(None))
        if filters.max_price_per_sqm is not None:
            query = query.where(price <= filters.max_price_per_sqm)
        if filters.max_minimum_order_amount is not None:
            query = query.where(Vendor.minimum_order_amount <= filters.max_minimum_order_amount)
        if filters.max_service_days is not None:
            query = query.where(Vendor.estimated_service_days <= filters.max_service_days)
        if filters.min_average_rating is not None:
            query = query.where(reviews.c.average_rating >= filters.min_average_rating)
        if filters.available_pickup or filters.pickup_from is not None:
            query = query.where(next_pickup.is_not(None))
        sort = {
            "company_name": func.lower(Vendor.company_name),
            "minimum_order_amount": Vendor.minimum_order_amount,
            "estimated_service_days": Vendor.estimated_service_days,
            "price_per_sqm": price, "next_available_pickup": next_pickup,
            "average_rating": reviews.c.average_rating,
        }[filters.sort_by]
        ordered = sort.desc() if filters.sort_order == "desc" else sort.asc()
        order_by = (ordered.nulls_last(), Vendor.id)
        if recommend:
            capacity = func.coalesce(availability.c.capacity, 0)
            distance = null()
            if origin is not None:
                query = query.outerjoin(VendorFacilityLocation, VendorFacilityLocation.vendor_id == Vendor.id)
                distance = facility_distance_km(origin)
            score = recommendation_score(price, reviews, next_pickup, capacity, distance,
                                         with_distance=origin is not None).label("recommendation_score")
            query = query.add_columns(capacity, distance, score)
            order_by = (next_pickup.is_(None), score.desc(), next_pickup.asc().nulls_last(), Vendor.id)
        rows = session.execute(query.order_by(*order_by).offset(filters.offset).limit(filters.limit + 1)).all()
        selected = rows[:filters.limit]
        grouped = {row[0].id: [] for row in selected}
        if grouped:
            for area, district, city in session.execute(areas.where(
                VendorServiceArea.vendor_id.in_(grouped),
            ).order_by(City.name, District.name, VendorServiceArea.id)):
                grouped[area.vendor_id].append((area, district, city))
        return selected, grouped, len(rows) > filters.limit
