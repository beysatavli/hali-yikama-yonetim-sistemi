from typing import Annotated
from uuid import uuid4

from fastapi import APIRouter, Depends, HTTPException, Query, Response
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.auth.admin import active_admin
from app.auth.appointment_access import require_active_user
from app.auth.dependencies import get_current_user_id
from app.database import get_db
from app.models.notification_delivery import NotificationDelivery, UserNotificationChannel
from app.models.user import User
from app.routes.private_uploads import PRIVATE_HEADERS
from app.schemas.notification_delivery import (
    DeliveryPage, DeliveryQuery, ExternalChannel, NotificationChannelRead, NotificationChannelWrite,
)


router = APIRouter(prefix="/api", tags=["Bildirim gönderimi"])
Db = Annotated[Session, Depends(get_db)]
UserId = Annotated[int, Depends(get_current_user_id)]
CHANNELS = ("email", "sms", "push")


def active_user(db: Session, user_id: int, *, lock: bool = False) -> User:
    try:
        return require_active_user(db, user_id, lock=lock)
    except PermissionError as error:
        raise HTTPException(403, detail=str(error)) from error


@router.get("/notifications/channels", response_model=list[NotificationChannelRead])
def notification_channels(response: Response, user_id: UserId, db: Db):
    user = active_user(db, user_id)
    response.headers.update(PRIVATE_HEADERS)
    rows = db.scalars(select(UserNotificationChannel).where(UserNotificationChannel.user_id == user_id))
    enabled = {
        row.channel for row in rows if row.destination and (
            row.channel == "push" or row.destination == (user.email if row.channel == "email" else user.phone_number)
        )
    }
    return [NotificationChannelRead(channel=channel, enabled=channel in enabled) for channel in CHANNELS]


@router.put("/notifications/channels/{channel}", response_model=NotificationChannelRead)
def set_notification_channel(
    channel: ExternalChannel, body: NotificationChannelWrite, response: Response, user_id: UserId, db: Db,
):
    user = active_user(db, user_id, lock=True)
    response.headers.update(PRIVATE_HEADERS)
    if body.device_token is not None and (channel != "push" or not body.enabled):
        raise HTTPException(422, detail="Cihaz anahtarı yalnız etkin push bildirimi için gönderilebilir.")
    destination = None
    if body.enabled:
        destination = {"email": user.email, "sms": user.phone_number, "push": body.device_token}[channel]
        if not destination:
            raise HTTPException(422, detail="Bu kanal için kayıtlı iletişim bilgisi veya cihaz anahtarı gereklidir.")

    row = db.get(UserNotificationChannel, (user_id, channel))
    if row is None:
        db.add(UserNotificationChannel(user_id=user_id, channel=channel, destination=destination))
    elif row.destination != destination:
        row.destination = destination
        row.revision = uuid4()
    try:
        db.commit()
    except IntegrityError as error:
        db.rollback()
        if getattr(getattr(error.orig, "diag", None), "constraint_name", None) != (
            "user_notification_channels_push_destination_idx"
        ):
            raise
        raise HTTPException(409, detail="Bu cihaz başka bir hesapta bildirim için kayıtlı.") from error
    return NotificationChannelRead(channel=channel, enabled=body.enabled)


@router.get("/admin/notification-deliveries", response_model=DeliveryPage, dependencies=[Depends(active_admin)])
def notification_deliveries(query: Annotated[DeliveryQuery, Query()], response: Response, db: Db):
    response.headers.update(PRIVATE_HEADERS)
    filters = query.model_dump(exclude_none=True, exclude={"offset", "limit"})
    statement = select(NotificationDelivery).filter_by(**filters).order_by(
        NotificationDelivery.id.desc(),
    ).offset(query.offset).limit(query.limit + 1)
    rows = db.scalars(statement).all()
    return DeliveryPage(items=rows[:query.limit], has_more=len(rows) > query.limit)
