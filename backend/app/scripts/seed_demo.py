"""Yalnızca ayrı yerel demo veritabanı için tekrar çalıştırılabilir kurgusal veri."""
from datetime import datetime, time, timedelta, timezone
from decimal import Decimal
from zoneinfo import ZoneInfo

from sqlalchemy import func, select
from sqlalchemy.engine import make_url
from sqlalchemy.orm import Session

from app.database import DATABASE_URL, SessionLocal
from app.demo_environment import is_demo_database
from app.models import Carpet, CarpetType, Role, User, Vendor, VendorServiceModel, VendorStaff, VendorStaffRole, VendorTimeSlot, Vehicle
from app.models import City, District, VendorServiceArea
from app.models.campaign import Campaign
from app.models.stain_type import StainType
from app.models.system_parameter import SystemParameter
from app.models.vendor_stain_price import VendorStainPrice
from app.services.system_parameter_service import PLATFORM_PARAMETERS
from app.services.user_service import password_hash


PASSWORD = "Demo12345!"
ACCOUNTS = (
    ("5552000001", "Demo Müşteri", "customer"),
    ("5552000002", "Demo Firma Sahibi", "vendor_owner"),
    ("5552000003", "Demo Kurye", "customer"),
    ("5552000004", "Demo Personel Adayı", "customer"),
    ("5552000099", "Demo Yönetici", "admin"),
    ("5552000005", "Demo Karşılaştırma Firma Sahibi", "vendor_owner"),
)


def require_demo_database():
    url = make_url(DATABASE_URL)
    if not is_demo_database(url):
        raise RuntimeError("Demo verileri yalnızca DEMO_MODE=1 ve yerel hali_yikama_demo veritabanında kurulabilir.")


def seed_demo_vendor(session: Session, owner: User, admin_id: int, name: str, service_days: int) -> Vendor:
    vendor = session.scalar(select(Vendor).where(Vendor.owner_user_id == owner.id))
    if vendor is None:
        vendor = Vendor(
            owner_user_id=owner.id, company_name=name,
            description="Demo firma · Kadıköy ve çevresinde halı bakım hizmeti.",
            phone_number=owner.phone_number, status="approved", reviewed_by=admin_id,
            reviewed_at=datetime.now(timezone.utc), estimated_service_days=service_days, minimum_order_amount=0,
        )
        session.add(vendor)
        session.flush()
    return vendor


def seed_demo_presentation_data(session, vendor_id: int, admin_id: int):
    now = datetime.now(timezone.utc)
    if session.scalar(select(Campaign.id).where(
        Campaign.vendor_id == vendor_id, Campaign.campaign_type == "featured_vendor",
        Campaign.name == "Demo öne çıkan firma",
    )) is None:
        session.add(Campaign(
            vendor_id=vendor_id, created_by=admin_id, campaign_type="featured_vendor", name="Demo öne çıkan firma",
            status="active", starts_at=now - timedelta(days=1), ends_at=now + timedelta(days=90),
        ))
    if session.scalar(select(Campaign.id).where(Campaign.campaign_code == "DEMO10")) is None:
        session.add(Campaign(
            vendor_id=vendor_id, created_by=admin_id, campaign_type="discount", name="Demo %10 indirim",
            campaign_code="DEMO10", discount_type="percentage", discount_value=Decimal("10"),
            status="active", starts_at=now - timedelta(days=1), ends_at=now + timedelta(days=90),
        ))
    coffee = session.scalar(select(StainType.id).where(StainType.code == "coffee", StainType.is_active.is_(True)))
    if coffee is not None and session.scalar(select(VendorStainPrice.id).where(
        VendorStainPrice.vendor_id == vendor_id, VendorStainPrice.stain_type_id == coffee,
    )) is None:
        session.add(VendorStainPrice(
            vendor_id=vendor_id, stain_type_id=coffee, unit_price=Decimal("45"), pricing_unit="per_stain",
        ))

    for key, value in {
        "platform.maintenance_mode": False,
        "platform.support_phone": "5552000099",
        "platform.support_email": "destek@hali-demo.invalid",
    }.items():
        if session.scalar(select(SystemParameter.id).where(SystemParameter.parameter_key == key)) is None:
            _, value_type, category = PLATFORM_PARAMETERS[key]
            session.add(SystemParameter(
                parameter_key=key, parameter_value=value, value_type=value_type, category=category, updated_by=admin_id,
            ))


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
        vendor = seed_demo_vendor(session, owner, admin.id, "Moda Halı Bakım", 3)
        comparison_vendor = seed_demo_vendor(session, users["5552000005"], admin.id, "Cadde Halı Bakım", 4)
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
        types = session.scalars(select(CarpetType).where(CarpetType.is_active.is_(True))).all()
        for pricing_vendor, wool_price, other_price, pickup_fee, delivery_fee in (
            (vendor, 140, 100, 0, 0),
            (comparison_vendor, 125, 95, 25, 15),
        ):
            if session.scalar(select(VendorServiceArea.id).where(
                VendorServiceArea.vendor_id == pricing_vendor.id, VendorServiceArea.district_id == district.id,
            )) is None:
                session.add(VendorServiceArea(
                    vendor_id=pricing_vendor.id, district_id=district.id,
                    pickup_fee=Decimal(pickup_fee), delivery_fee=Decimal(delivery_fee),
                ))
            for carpet_type in types:
                if session.scalar(select(VendorServiceModel.id).where(
                    VendorServiceModel.vendor_id == pricing_vendor.id,
                    VendorServiceModel.carpet_type_id == carpet_type.id,
                )) is None:
                    price = wool_price if carpet_type.code == "wool" else other_price
                    session.add(VendorServiceModel(
                        vendor_id=pricing_vendor.id, carpet_type_id=carpet_type.id, price_per_sqm=Decimal(price),
                    ))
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
        seed_demo_presentation_data(session, vendor.id, admin.id)
        session.commit()
        print("Demo verileri hazır. Mevcut kayıtlar ve parolalar korundu.")
        for phone, name, _ in ACCOUNTS:
            print(f"{name}: {phone} / {PASSWORD}")
        print(f"Personel adayı kullanıcı numarası: {users['5552000004'].id}")


if __name__ == "__main__":
    seed_demo()
