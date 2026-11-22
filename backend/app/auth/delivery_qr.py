from dataclasses import dataclass
from datetime import datetime, timedelta, timezone
from hmac import digest
from uuid import uuid4

import jwt

from app.auth.jwt import ALGORITHM, SECRET_KEY


QR_PREFIX = "hali-yikama:delivery-qr:"
QR_AUDIENCE = "hali-yikama-delivery-confirmation"
QR_LIFETIME = timedelta(minutes=5)
QR_KEY = digest(SECRET_KEY.encode(), b"hali-yikama/delivery-qr/v1", "sha256")


@dataclass(frozen=True, slots=True)
class DeliveryQRClaims:
    task_id: int
    order_item_id: int
    customer_id: int
    staff_id: int


def create_delivery_qr(claims: DeliveryQRClaims) -> tuple[str, datetime]:
    now = datetime.now(timezone.utc).replace(microsecond=0)
    expires_at = now + QR_LIFETIME
    payload = {
        "task_id": claims.task_id,
        "order_item_id": claims.order_item_id,
        "customer_id": claims.customer_id,
        "staff_id": claims.staff_id,
        "iat": now,
        "exp": expires_at,
        "aud": QR_AUDIENCE,
        "jti": str(uuid4()),
    }
    token = jwt.encode(payload, QR_KEY, algorithm=ALGORITHM)
    return QR_PREFIX + token, expires_at


def read_delivery_qr(qr_payload: str) -> DeliveryQRClaims:
    claim_names = ("task_id", "order_item_id", "customer_id", "staff_id")
    try:
        if not qr_payload.startswith(QR_PREFIX):
            raise jwt.InvalidTokenError()
        payload = jwt.decode(
            qr_payload.removeprefix(QR_PREFIX),
            QR_KEY,
            algorithms=[ALGORITHM],
            audience=QR_AUDIENCE,
            options={"require": [*claim_names, "iat", "exp", "aud", "jti"]},
        )
        claims = {key: payload[key] for key in claim_names}
        if any(type(value) is not int or not 0 < value < 2**63 for value in claims.values()):
            raise jwt.InvalidTokenError()
        return DeliveryQRClaims(**claims)
    except jwt.PyJWTError as error:
        raise ValueError("Teslim QR kodu geçersiz veya süresi dolmuş.") from error
