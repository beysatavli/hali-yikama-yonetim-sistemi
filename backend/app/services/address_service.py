from datetime import datetime, timezone

from sqlalchemy import select, update
from sqlalchemy.orm import Session, joinedload

from app.models.address import Address
from app.models.location import District


class AddressService:
    @staticmethod
    def active_addresses(user_id: int):
        return select(Address).where(Address.user_id == user_id, Address.deleted_at.is_(None)).options(
            joinedload(Address.district).joinedload(District.city)
        )

    @staticmethod
    def list_addresses(session: Session, user_id: int, offset: int, limit: int):
        query = AddressService.active_addresses(user_id)
        return session.scalars(query.order_by(Address.is_default.desc(), Address.id).offset(offset).limit(limit)).all()

    @staticmethod
    def get_address(session: Session, user_id: int, address_id: int) -> Address:
        address = session.scalar(AddressService.active_addresses(user_id).where(Address.id == address_id))
        if address is None:
            raise LookupError("Adres bulunamadı.")
        return address

    @staticmethod
    def save(session: Session, user_id: int, values: dict, address: Address | None = None) -> Address:
        if "district_id" in values and session.get(District, values["district_id"]) is None:
            raise LookupError("İlçe bulunamadı.")
        for field, value in values.items():
            if isinstance(value, str) and "\x00" in value:
                raise ValueError(f"{field} geçersiz karakter içeriyor.")
        if address is None:
            address = Address(user_id=user_id)
        latitude = values.get("latitude", address.latitude)
        longitude = values.get("longitude", address.longitude)
        if (latitude is None) != (longitude is None):
            raise ValueError("Enlem ve boylam birlikte girilmelidir.")

        if values.get("is_default"):
            # All writes for this user's address book hold the same user row lock.
            previous = update(Address).where(
                Address.user_id == user_id, Address.deleted_at.is_(None), Address.is_default.is_(True),
            )
            if address.id is not None:
                previous = previous.where(Address.id != address.id)
            session.execute(previous.values(is_default=False))
        for field, value in values.items():
            setattr(address, field, value)
        session.add(address)
        session.commit()
        return address

    @staticmethod
    def delete(session: Session, address: Address):
        address.is_default = False
        address.deleted_at = datetime.now(timezone.utc)
        session.commit()
