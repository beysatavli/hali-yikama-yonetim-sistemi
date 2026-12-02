from fastapi import Depends, HTTPException
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer

from app.auth.jwt import decode_access_token


security = HTTPBearer()


def get_current_user_id(
    credentials: HTTPAuthorizationCredentials = Depends(security),
):
    token = credentials.credentials

    payload = decode_access_token(token)

    if payload is None:
        raise HTTPException(
            status_code=401,
            detail="Geçersiz veya süresi dolmuş token."
        )

    return payload["user_id"]

def require_role(required_role: str):
    def role_checker(
        credentials: HTTPAuthorizationCredentials = Depends(security),
    ):
        token = credentials.credentials
        payload = decode_access_token(token)

        if payload is None:
            raise HTTPException(
                status_code=401,
                detail="Geçersiz veya süresi dolmuş token.",
            )

        user_roles = set(payload.get("roles", []))
        role_groups = {
            "vendor": {"vendor_owner", "vendor_manager"},
            "vendor_staff": {
                "vendor_owner",
                "vendor_manager",
                "operations_staff",
                "courier",
                "quality_control",
            },
            "admin": {"admin", "super_admin"},
        }
        allowed_roles = role_groups.get(required_role, {required_role})
        if not user_roles.intersection(allowed_roles):
            raise HTTPException(
                status_code=403,
                detail="Bu işlem için yetkiniz yok.",
            )

        return payload

    return role_checker
