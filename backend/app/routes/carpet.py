from contextlib import contextmanager

from fastapi import APIRouter, Depends, HTTPException, Response
from sqlalchemy.exc import DBAPIError, IntegrityError
from sqlalchemy.orm import Session

from app.auth.dependencies import require_role
from app.database import get_db
from app.routes.private_uploads import PRIVATE_HEADERS
from app.schemas.carpet import CarpetCreate, CarpetStatusUpdate
from app.schemas.carpet_maintenance_reminder import MaintenanceReminderRead, MaintenanceReminderWrite
from app.services.carpet_maintenance_reminder_service import get_reminder, pause_reminder, save_reminder
from app.services.carpet_service import CarpetService


router = APIRouter(
    prefix="/api/carpets",
    tags=["Carpets"],
)


@contextmanager
def carpet_errors(session):
    try:
        yield
    except LookupError as error:
        session.rollback()
        raise HTTPException(404, detail=str(error)) from error
    except PermissionError as error:
        session.rollback()
        raise HTTPException(403, detail=str(error)) from error
    except (ValueError, IntegrityError) as error:
        session.rollback()
        raise HTTPException(409, detail="Halı bilgileri mevcut kayıtlarla uyumlu değil.") from error
    except DBAPIError as error:
        session.rollback()
        if getattr(error.orig, "sqlstate", None) in {"P0001", "40001", "40P01", "55P03"}:
            raise HTTPException(409, detail="Halı kaydı değişmiş; güncel bilgileri tekrar alın.") from error
        raise


def serialize_carpet(carpet):
    return {
        "id": carpet.id,
        "customer_id": carpet.customer_id,
        "carpet_type_id": carpet.carpet_type_id,
        "name": carpet.name,
        "length_m": float(carpet.length_m) if carpet.length_m is not None else None,
        "width_m": float(carpet.width_m) if carpet.width_m is not None else None,
        "sqm": float(carpet.sqm) if carpet.sqm is not None else None,
        "color": carpet.color,
        "texture": carpet.texture,
        "description": carpet.description,
        "has_stains": carpet.has_stains,
        "is_active": carpet.is_active,
    }


@router.get("/customer/{customer_id}")
def get_customer_carpets(
    customer_id: int,
    include_inactive: bool = False,
    user: dict = Depends(require_role("customer")),
    session: Session = Depends(get_db),
):
    if customer_id != user["user_id"]:
        raise HTTPException(status_code=404, detail="Halılar bulunamadı.")

    with carpet_errors(session):
        carpets = CarpetService.get_customer_carpets(session, customer_id, include_inactive=include_inactive)
        return [serialize_carpet(carpet) for carpet in carpets]


@router.get("/{carpet_id}")
def get_carpet(
    carpet_id: int,
    user: dict = Depends(require_role("customer")),
    session: Session = Depends(get_db),
):
    with carpet_errors(session):
        carpet = CarpetService.get_carpet_by_id(session, carpet_id, user["user_id"])

    if carpet is None:
        raise HTTPException(status_code=404, detail="Halı bulunamadı.")

    return serialize_carpet(carpet)


@router.post("/", status_code=201)
def create_carpet(
    carpet_data: CarpetCreate,
    user: dict = Depends(require_role("customer")),
    session: Session = Depends(get_db),
):
    with carpet_errors(session):
        carpet = CarpetService.create_carpet(session, user["user_id"], carpet_data)
        return serialize_carpet(carpet)


@router.put("/{carpet_id}")
def update_carpet(
    carpet_id: int,
    carpet_data: CarpetCreate,
    user: dict = Depends(require_role("customer")),
    session: Session = Depends(get_db),
):
    with carpet_errors(session):
        carpet = CarpetService.update_carpet(session, carpet_id, user["user_id"], carpet_data)

    if carpet is None:
        raise HTTPException(status_code=404, detail="Halı bulunamadı.")

    return serialize_carpet(carpet)


@router.patch("/{carpet_id}/active")
def set_carpet_active(carpet_id: int, data: CarpetStatusUpdate,
                      user: dict = Depends(require_role("customer")), session: Session = Depends(get_db)):
    with carpet_errors(session):
        carpet = CarpetService.set_active(session, carpet_id, user["user_id"], data.is_active)
        if carpet is None:
            raise HTTPException(404, detail="Halı bulunamadı.")
        return serialize_carpet(carpet)


@router.get("/{carpet_id}/maintenance-reminder", response_model=MaintenanceReminderRead | None)
def get_maintenance_reminder(
    carpet_id: int, response: Response, user: dict = Depends(require_role("customer")),
    session: Session = Depends(get_db),
):
    with carpet_errors(session):
        reminder = get_reminder(session, user["user_id"], carpet_id)
    response.headers.update(PRIVATE_HEADERS)
    return reminder


@router.put("/{carpet_id}/maintenance-reminder", response_model=MaintenanceReminderRead)
def save_maintenance_reminder(
    carpet_id: int, data: MaintenanceReminderWrite, response: Response,
    user: dict = Depends(require_role("customer")), session: Session = Depends(get_db),
):
    with carpet_errors(session):
        reminder = save_reminder(session, user["user_id"], carpet_id, data)
    response.headers.update(PRIVATE_HEADERS)
    return reminder


@router.delete("/{carpet_id}/maintenance-reminder", status_code=204)
def pause_maintenance_reminder(
    carpet_id: int, user: dict = Depends(require_role("customer")), session: Session = Depends(get_db),
):
    with carpet_errors(session):
        pause_reminder(session, user["user_id"], carpet_id)
    return Response(status_code=204, headers=PRIVATE_HEADERS)
