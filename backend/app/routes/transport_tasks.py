from contextlib import contextmanager

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy.exc import DBAPIError, IntegrityError
from sqlalchemy.orm import Session

from app.auth.dependencies import require_role
from app.database import get_db
from app.models.transport_task import PickupItemCount
from app.schemas.transport_task import (
    PickupCompletionRead, PickupCompletionWrite, TransportTaskCreate, TransportTaskHistoryRead,
    TransportTaskRead, TransportTaskStatusUpdate,
)
from app.services.transport_task_service import TransportTaskService


router = APIRouter(prefix="/api/transport-tasks", tags=["Transport Tasks"])


@contextmanager
def transport_errors(session: Session):
    try:
        yield
    except LookupError as error:
        session.rollback()
        raise HTTPException(status_code=404, detail=str(error)) from error
    except PermissionError as error:
        session.rollback()
        raise HTTPException(status_code=403, detail=str(error)) from error
    except ValueError as error:
        session.rollback()
        raise HTTPException(status_code=409, detail=str(error)) from error
    except IntegrityError as error:
        session.rollback()
        raise HTTPException(status_code=409, detail="Taşıma görevi mevcut kayıtlarla çakışıyor.") from error
    except DBAPIError as error:
        session.rollback()
        if getattr(error.orig, "sqlstate", None) in {"P0001", "40001", "40P01"}:
            raise HTTPException(status_code=409, detail="Taşıma kaynakları veya randevu değişmiş; güncel bilgileri alıp tekrar deneyin.") from error
        raise


@router.post("/", response_model=TransportTaskRead, status_code=201)
def create_task(
    data: TransportTaskCreate,
    user: dict = Depends(require_role("vendor_staff")),
    session: Session = Depends(get_db),
):
    with transport_errors(session):
        return TransportTaskService.create_task(session, user["user_id"], data.model_dump())


@router.get("/vendor/{vendor_id}/assignment-options")
def assignment_options(
    vendor_id: int,
    user: dict = Depends(require_role("vendor_staff")),
    session: Session = Depends(get_db),
):
    with transport_errors(session):
        return TransportTaskService.assignment_options(session, user["user_id"], vendor_id)


@router.get("/vendor/{vendor_id}", response_model=list[TransportTaskRead])
def list_tasks(
    vendor_id: int,
    offset: int = Query(default=0, ge=0),
    limit: int = Query(default=100, ge=1, le=200),
    user: dict = Depends(require_role("vendor_staff")),
    session: Session = Depends(get_db),
):
    with transport_errors(session):
        return TransportTaskService.list_tasks(session, user["user_id"], vendor_id, offset=offset, limit=limit)


@router.get("/{task_id}", response_model=TransportTaskRead)
def get_task(
    task_id: int,
    user: dict = Depends(require_role("vendor_staff")),
    session: Session = Depends(get_db),
):
    with transport_errors(session):
        return TransportTaskService.get_task(session, user["user_id"], task_id)


@router.get("/{task_id}/context")
def task_context(task_id: int, user: dict = Depends(require_role("vendor_staff")), session: Session = Depends(get_db)):
    with transport_errors(session):
        return TransportTaskService.task_context(session, user["user_id"], task_id)


@router.post("/{task_id}/complete-pickup", response_model=PickupCompletionRead)
def complete_pickup(
    task_id: int, data: PickupCompletionWrite | None = None, user: dict = Depends(require_role("vendor_staff")),
    session: Session = Depends(get_db),
):
    with transport_errors(session):
        task = TransportTaskService.complete_pickup(
            session, user["user_id"], task_id, data.picked_up_count if data is not None else None,
        )
        recorded = session.get(PickupItemCount, task.id) if data is not None else None
        return {**TransportTaskRead.model_validate(task).model_dump(), "pickup_count": recorded}


@router.patch("/{task_id}/status", response_model=TransportTaskRead)
def update_status(
    task_id: int,
    data: TransportTaskStatusUpdate,
    user: dict = Depends(require_role("vendor_staff")),
    session: Session = Depends(get_db),
):
    with transport_errors(session):
        return TransportTaskService.update_status(session, user["user_id"], task_id, data.status)


@router.get("/{task_id}/history", response_model=list[TransportTaskHistoryRead])
def task_history(
    task_id: int,
    offset: int = Query(default=0, ge=0),
    limit: int = Query(default=100, ge=1, le=200),
    user: dict = Depends(require_role("vendor_staff")),
    session: Session = Depends(get_db),
):
    with transport_errors(session):
        return TransportTaskService.task_history(session, user["user_id"], task_id, offset=offset, limit=limit)
