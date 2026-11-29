"""Yalnızca ayrı yerel demo veritabanı için tekrar çalıştırılabilir kurgusal veri."""
import os
from datetime import datetime, time, timedelta, timezone
from decimal import Decimal
from zoneinfo import ZoneInfo

from sqlalchemy import func, select
from sqlalchemy.engine import make_url

from app.database import DATABASE_URL, SessionLocal
from app.models import Carpet, CarpetType, Role, User, Vendor, VendorServiceModel, VendorStaff, VendorStaffRole, VendorTimeSlot, Vehicle
from app.models import City, District, VendorServiceArea
from app.services.user_service import password_hash


PASSWORD = "Demo12345!"
ACCOUNTS = (
    ("5552000001", "Demo Müşteri", "customer"),
    ("5552000002", "Demo Firma Sahibi", "vendor_owner"),
    ("5552000003", "Demo Kurye", "customer"),
    ("5552000004", "Demo Personel Adayı", "customer"),
    ("5552000099", "Demo Yönetici", "admin"),
)


def require_demo_database():
    url = make_url(DATABASE_URL)
    if (os.getenv("DEMO_MODE") != "1" or url.database != "hali_yikama_demo"
            or url.host not in {"127.0.0.1", "localhost"} or str(url.port) != os.getenv("DEMO_DB_PORT", "55440")
            or url.query
            or not url.drivername.startswith("postgresql")):
        raise RuntimeError("Demo verileri yalnızca DEMO_MODE=1 ve yerel hali_yikama_demo veritabanında kurulabilir.")


def seed_demo():
    require_demo_database()
    with SessionLocal() as session:
        users = {}
        for phone, name, role_code in ACCOUNTS:
            user = session.scalar(select(User).where(User.phone_number == phone))
            if user is None:
                role = session.scalar(select(Role).where(Role.code == role_code))
                user = User(full_name=name, phone_number=phone, password_hash=password_hash.hash(PASSWORD), roles=[role])
                session.add(user)
                session.flush()
            users[phone] = user
        owner, customer, courier, admin = (users[p] for p in ("5552000002", "5552000001", "5552000003", "5552000099"))
        vendor = session.scalar(select(Vendor).where(Vendor.owner_user_id == owner.id))
        if vendor is None:
            vendor = Vendor(owner_user_id=owner.id, company_name="Moda Halı Bakım", description="Demo firma · Kadıköy ve çevresinde halı bakım hizmeti.",
                            phone_number="5552000002", status="approved", reviewed_by=admin.id,
                            reviewed_at=datetime.now(timezone.utc), estimated_service_days=3, minimum_order_amount=0)
            session.add(vendor)
            session.flush()
        city = session.scalar(select(City).where(City.plate_code == "34"))
        if city is None:
            city = City(plate_code="34", name="İstanbul")
            session.add(city)
            session.flush()
        district = session.scalar(select(District).where(District.city_id == city.id, func.lower(District.name) == func.lower("Kadıköy")))
        if district is None:
            district = District(city_id=city.id, name="Kadıköy")
            session.add(district)
            session.flush()
        if session.scalar(select(VendorServiceArea.id).where(
            VendorServiceArea.vendor_id == vendor.id, VendorServiceArea.district_id == district.id,
        )) is None:
            session.add(VendorServiceArea(vendor_id=vendor.id, district_id=district.id))
        types = session.scalars(select(CarpetType).where(CarpetType.is_active.is_(True))).all()
        for carpet_type in types:
            if session.scalar(select(VendorServiceModel.id).where(
                VendorServiceModel.vendor_id == vendor.id, VendorServiceModel.carpet_type_id == carpet_type.id
            )) is None:
                session.add(VendorServiceModel(vendor_id=vendor.id, carpet_type_id=carpet_type.id,
                                              price_per_sqm=Decimal("140") if carpet_type.code == "wool" else Decimal("100")))
        wool = next(t for t in types if t.code == "wool")
        for name, length, width in (("Salon halısı", 3, 2), ("Çalışma odası kilimi", 2, 1)):
            if session.scalar(select(Carpet.id).where(Carpet.customer_id == customer.id, Carpet.name == name)) is None:
                session.add(Carpet(customer_id=customer.id, name=name, carpet_type_id=wool.id, length_m=length, width_m=width, color="Bej"))
        staff = session.scalar(select(VendorStaff).where(VendorStaff.vendor_id == vendor.id, VendorStaff.user_id == courier.id))
        if staff is None:
            staff = VendorStaff(vendor_id=vendor.id, user_id=courier.id)
            session.add(staff)
            session.flush()
            session.add(VendorStaffRole(staff_id=staff.id, role_code="courier", assigned_by=owner.id))
        if session.scalar(select(Vehicle.id).where(Vehicle.license_plate == "34DEMO01")) is None:
            session.add(Vehicle(vendor_id=vendor.id, license_plate="34DEMO01", brand="Demo", model="Servis aracı", capacity_sqm=Decimal("100")))
        zone = ZoneInfo("Europe/Istanbul")
        for day in range(1, 8):
            start = datetime.combine(datetime.now(zone).date() + timedelta(days=day), time(10), tzinfo=zone)
            end = start + timedelta(hours=2)
            if session.scalar(select(VendorTimeSlot.id).where(
                VendorTimeSlot.vendor_id == vendor.id, VendorTimeSlot.slot_type == "pickup",
                VendorTimeSlot.starts_at == start, VendorTimeSlot.ends_at == end,
            )) is None:
                session.add(VendorTimeSlot(vendor_id=vendor.id, slot_type="pickup", starts_at=start, ends_at=end, max_appointments=10))
        session.commit()
        print("Demo verileri hazır. Mevcut kayıtlar ve parolalar korundu.")
        for phone, name, _ in ACCOUNTS:
            print(f"{name}: {phone} / {PASSWORD}")
        print(f"Personel adayı kullanıcı numarası: {users['5552000004'].id}")


if __name__ == "__main__":
    seed_demo()
