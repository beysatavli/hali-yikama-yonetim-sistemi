from dataclasses import dataclass
from datetime import datetime, timedelta
from math import asin, cos, radians, sin, sqrt

from pydantic import ValidationError
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.auth.vendor_resources import resource_vendor
from app.models.appointment import Appointment
from app.models.order_address import OrderAddress
from app.models.vendor_time_slot import VendorTimeSlot
from app.schemas.route_plan import Coordinates, PlannedStop, RoutePlan, RoutePlanRequest, UnplannedStop
from app.services.transport_task_service import DISPATCH_ROLES


@dataclass(frozen=True)
class RouteStop:
    appointment_id: int
    location: Coordinates
    earliest: datetime
    latest: datetime


def distance_km(origin: Coordinates, destination: Coordinates) -> float:
    origin_lat, destination_lat = radians(origin.latitude), radians(destination.latitude)
    delta_lon = radians(destination.longitude - origin.longitude)
    square = sin((destination_lat - origin_lat) / 2) ** 2
    square += cos(origin_lat) * cos(destination_lat) * sin(delta_lon / 2) ** 2
    return 6371.0088 * 2 * asin(sqrt(min(1, max(0, square))))


def plan_route(db: Session, user_id: int, vendor_id: int, request: RoutePlanRequest) -> RoutePlan:
    resource_vendor(db, user_id, vendor_id, DISPATCH_ROLES)
    rows = db.execute(
        select(Appointment.id, Appointment.status, OrderAddress.latitude, OrderAddress.longitude,
               VendorTimeSlot.starts_at, VendorTimeSlot.ends_at)
        .join(OrderAddress, OrderAddress.id == Appointment.address_id)
        .join(VendorTimeSlot, VendorTimeSlot.id == Appointment.time_slot_id)
        .where(Appointment.vendor_id == vendor_id, Appointment.id.in_(request.appointment_ids))
        .order_by(Appointment.id)
    ).all()
    if len(rows) != len(request.appointment_ids):
        raise LookupError("Seçilen randevular bulunamadı.")

    unplanned = []
    pending = []
    for appointment_id, status, latitude, longitude, earliest, latest in rows:
        if status != "confirmed":
            unplanned.append(UnplannedStop(appointment_id=appointment_id, reason="not_confirmed"))
            continue
        try:
            location = Coordinates(latitude=latitude, longitude=longitude)
        except ValidationError:
            unplanned.append(UnplannedStop(appointment_id=appointment_id, reason="missing_coordinates"))
            continue
        pending.append(RouteStop(appointment_id, location, earliest, latest))

    clock, location = request.starts_at, request.origin
    service_time = timedelta(minutes=request.stop_minutes)
    planned = []
    total = 0.0
    while pending:
        reachable = []
        for stop in pending:
            distance = distance_km(location, stop.location)
            travel_time = timedelta(hours=distance / request.speed_kmh)
            if travel_time + service_time > stop.latest - clock:
                continue
            starts = max(clock + travel_time, stop.earliest)
            if service_time <= stop.latest - starts:
                reachable.append((starts + service_time, distance, stop.appointment_id, starts, stop))
        if not reachable:
            break
        # Earlier completion keeps later appointment windows open; distance breaks ties.
        clock, distance, appointment_id, starts, stop = min(reachable)
        planned.append(PlannedStop(
            appointment_id=appointment_id, starts_at=starts, ends_at=clock, distance_km=round(distance, 2),
        ))
        pending.remove(stop)
        location = stop.location
        total += distance

    unplanned.extend(UnplannedStop(
        appointment_id=stop.appointment_id, reason="time_window_unreachable",
    ) for stop in pending)
    return RoutePlan(total_distance_km=round(total, 2), stops=planned, unplanned=unplanned)
