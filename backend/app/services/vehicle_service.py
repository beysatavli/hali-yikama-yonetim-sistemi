from datetime import datetime, timezone

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.auth.vendor_resources import FLEET_MANAGERS, resource_vendor
from app.models.transport_task import TransportTask
from app.models.vehicle import Vehicle


class VehicleService:
    @staticmethod
    def _vehicle(session: Session, user_id: int, vehicle_id: int, *, lock=False):
        vendor_id = session.scalar(select(Vehicle.vendor_id).where(Vehicle.id == vehicle_id))
        if vendor_id is None:
            raise LookupError("Araç bulunamadı.")
        resource_vendor(session, user_id, vendor_id, FLEET_MANAGERS, lock=lock)
        query = select(Vehicle).where(Vehicle.id == vehicle_id).execution_options(populate_existing=True)
        return session.scalar(query.with_for_update() if lock else query)

    @staticmethod
    def _require_free(session: Session, vehicle_id: int):
        if session.scalar(select(TransportTask.id).where(
            TransportTask.vehicle_id == vehicle_id, TransportTask.status.in_({"assigned", "in_progress"})
        ).limit(1)) is not None:
            raise ValueError("Aracın açık taşıma görevi var; önce görevi tamamlayın veya yeniden atayın.")

    @staticmethod
    def create_vehicle(session: Session, user_id: int, vendor_id: int, data: dict):
        resource_vendor(session, user_id, vendor_id, FLEET_MANAGERS, lock=True)
        vehicle = Vehicle(vendor_id=vendor_id, **data)
        session.add(vehicle)
        session.commit()
        session.refresh(vehicle)
        return vehicle

    @staticmethod
    def list_vehicles(session: Session, user_id: int, vendor_id: int, *, active_only=False,
                      include_archived=False, offset=0, limit=100):
        resource_vendor(session, user_id, vendor_id, FLEET_MANAGERS)
        query = select(Vehicle).where(Vehicle.vendor_id == vendor_id)
        if not include_archived:
            query = query.where(Vehicle.deleted_at.is_(None))
        if active_only:
            query = query.where(Vehicle.status == "active", Vehicle.deleted_at.is_(None))
        return session.scalars(query.order_by(Vehicle.id).offset(offset).limit(limit)).all()

    @staticmethod
    def get_vehicle(session: Session, user_id: int, vehicle_id: int):
        return VehicleService._vehicle(session, user_id, vehicle_id)

    @staticmethod
    def update_vehicle(session: Session, user_id: int, vehicle_id: int, data: dict):
        vehicle = VehicleService._vehicle(session, user_id, vehicle_id, lock=True)
        if vehicle.deleted_at is not None:
            raise ValueError("Arşivlenmiş araç değiştirilemez.")
        changes = {key: value for key, value in data.items() if getattr(vehicle, key) != value}
        if changes.keys() - {"notes"}:
            VehicleService._require_free(session, vehicle.id)
        if "license_plate" in changes and session.scalar(select(TransportTask.id).where(
            TransportTask.vehicle_id == vehicle.id
        ).limit(1)) is not None:
            raise ValueError("Atama geçmişi olan aracın plakası değiştirilemez; yeni araç kaydı açın.")
        for key, value in changes.items():
            setattr(vehicle, key, value)
        vehicle.updated_at = datetime.now(timezone.utc)
        session.commit()
        session.refresh(vehicle)
        return vehicle

    @staticmethod
    def archive_vehicle(session: Session, user_id: int, vehicle_id: int):
        vehicle = VehicleService._vehicle(session, user_id, vehicle_id, lock=True)
        if vehicle.deleted_at is not None:
            raise ValueError("Araç zaten arşivlenmiş.")
        VehicleService._require_free(session, vehicle.id)
        vehicle.status = "inactive"
        vehicle.deleted_at = datetime.now(timezone.utc)
        vehicle.updated_at = datetime.now(timezone.utc)
        session.commit()
        session.refresh(vehicle)
        return vehicle
