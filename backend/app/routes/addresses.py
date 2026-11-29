from contextlib import contextmanager

from fastapi import APIRouter, Depends, HTTPException, Path, Query, Response
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.auth.appointment_access import require_active_customer
from app.auth.dependencies import require_role
from app.database import get_db
from app.models.address import Address
from app.schemas.address import AddressCreate, AddressUpdate
from app.services.address_service import AddressService


router = APIRouter(prefix="/api/addresses", tags=["Addresses"])
customer_role = require_role("customer")


@contextmanager
def address_errors(session: Session):
    try:
        yield
    except PermissionError as error:
        session.rollback()
        raise HTTPException(status_code=403, detail=str(error)) from error
    except LookupError as error:
        session.rollback()
        raise HTTPException(status_code=404, detail=str(error)) from error
    except ValueError as error:
        session.rollback()
        raise HTTPException(status_code=422, detail=str(error)) from error
    except IntegrityError as error:
        session.rollback()
        raise HTTPException(status_code=409, detail="Adres güncel kayıtlarla çakışıyor.") from error


def serialize_address(address: Address):
    return {
        "id": address.id,
        "district_id": address.district_id,
        "district_name": address.district.name,
        "city_id": address.district.city_id,
        "city_name": address.district.city.name,
        "title": address.title,
        "recipient_name": address.recipient_name,
        "recipient_phone": address.recipient_phone,
        "neighborhood": address.neighborhood,
        "address_line": address.address_line,
        "postal_code": address.postal_code,
        "directions": address.directions,
        "latitude": float(address.latitude) if address.latitude is not None else None,
        "longitude": float(address.longitude) if address.longitude is not None else None,
        "is_default": address.is_default,
    }


@router.get("")
def list_addresses(
    offset: int = Query(0, ge=0),
    limit: int = Query(50, ge=1, le=100),
    user: dict = Depends(customer_role),
    session: Session = Depends(get_db),
):
    with address_errors(session):
        customer = require_active_customer(session, user["user_id"])
        addresses = AddressService.list_addresses(session, customer.id, offset, limit)
        return [serialize_address(address) for address in addresses]


@router.get("/{address_id}")
def get_address(
    address_id: int = Path(gt=0, le=2**63 - 1),
    user: dict = Depends(customer_role),
    session: Session = Depends(get_db),
):
    with address_errors(session):
        customer = require_active_customer(session, user["user_id"])
        return serialize_address(AddressService.get_address(session, customer.id, address_id))


@router.post("", status_code=201)
def create_address(
    data: AddressCreate,
    user: dict = Depends(customer_role),
    session: Session = Depends(get_db),
):
    with address_errors(session):
        customer = require_active_customer(session, user["user_id"], lock=True)
        return serialize_address(AddressService.save(session, customer.id, data.model_dump()))


@router.patch("/{address_id}")
def update_address(
    data: AddressUpdate,
    address_id: int = Path(gt=0, le=2**63 - 1),
    user: dict = Depends(customer_role),
    session: Session = Depends(get_db),
):
    with address_errors(session):
        customer = require_active_customer(session, user["user_id"], lock=True)
        address = AddressService.get_address(session, customer.id, address_id)
        return serialize_address(AddressService.save(session, customer.id, data.model_dump(exclude_unset=True), address))


@router.delete("/{address_id}", status_code=204)
def delete_address(
    address_id: int = Path(gt=0, le=2**63 - 1),
    user: dict = Depends(customer_role),
    session: Session = Depends(get_db),
):
    with address_errors(session):
        customer = require_active_customer(session, user["user_id"], lock=True)
        AddressService.delete(session, AddressService.get_address(session, customer.id, address_id))
    return Response(status_code=204)
