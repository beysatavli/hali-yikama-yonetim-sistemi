from contextlib import contextmanager
from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, Path, Query, Response
from sqlalchemy.exc import DBAPIError, IntegrityError
from sqlalchemy.orm import Session

from app.auth.admin import active_admin
from app.auth.dependencies import require_role
from app.auth.vendor_resources import STAFF_MANAGERS, resource_vendor
from app.database import get_db
from app.routes.audit_request import AuditRequestId
from app.routes.private_uploads import PRIVATE_HEADERS
from app.schemas.subscription import (
    PlanCreate, PlanPage, PlanRead, PlanStatus, PlanWrite, SubscriptionCancel,
    SubscriptionCreate, SubscriptionPage, SubscriptionRead, SubscriptionStatus, SubscriptionUsage,
)
from app.services.subscription_plan_service import create_plan, get_plan, list_plans, update_plan
from app.services.subscription_usage_service import read_subscription_usage
from app.services.vendor_subscription_service import cancel_subscription, list_subscriptions, start_subscription


router = APIRouter(prefix="/api", tags=["Firma Abonelikleri"])
Db = Annotated[Session, Depends(get_db)]
Admin = Annotated[int, Depends(active_admin)]
VendorActor = Annotated[dict, Depends(require_role("vendor"))]
Id = Annotated[int, Path(gt=0, le=2**63 - 1)]
OptionalId = Annotated[int | None, Query(gt=0, le=2**63 - 1)]
Offset = Annotated[int, Query(ge=0, le=2**63 - 1)]
Limit = Annotated[int, Query(ge=1, le=100)]


@contextmanager
def subscription_errors(session: Session, response: Response):
    response.headers.update(PRIVATE_HEADERS)
    try:
        yield
    except LookupError as error:
        raise HTTPException(404, detail=str(error), headers=PRIVATE_HEADERS) from error
    except PermissionError as error:
        raise HTTPException(403, detail=str(error), headers=PRIVATE_HEADERS) from error
    except ValueError as error:
        raise HTTPException(409, detail=str(error), headers=PRIVATE_HEADERS) from error
    except IntegrityError as error:
        session.rollback()
        constraint = getattr(getattr(error.orig, "diag", None), "constraint_name", None)
        details = {
            "subscription_plans_plan_code_key": "Bu kodla bir abonelik paketi zaten var.",
            "vendor_subscriptions_one_current_per_vendor": "Firmanın zaten açık bir aboneliği var.",
        }
        raise HTTPException(
            409, detail=details.get(constraint, "Abonelik işlemi mevcut kayıtlarla çakışıyor."),
            headers=PRIVATE_HEADERS,
        ) from error
    except DBAPIError as error:
        session.rollback()
        raise HTTPException(503, detail="Abonelik işlemi şu anda kullanılamıyor.", headers=PRIVATE_HEADERS) from error


@router.get("/admin/subscription-plans", response_model=PlanPage)
def admin_plans(response: Response, db: Db, _: Admin, is_active: bool | None = None,
                offset: Offset = 0, limit: Limit = 25):
    with subscription_errors(db, response):
        return list_plans(db, is_active, offset, limit)


@router.post("/admin/subscription-plans", response_model=PlanRead, status_code=201)
def add_plan(body: PlanCreate, response: Response, db: Db, admin_id: Admin, request_id: AuditRequestId):
    with subscription_errors(db, response):
        return create_plan(db, body, admin_id, request_id)


@router.get("/admin/subscription-plans/{plan_id}", response_model=PlanRead)
def admin_plan(plan_id: Id, response: Response, db: Db, _: Admin):
    with subscription_errors(db, response):
        return get_plan(db, plan_id)


@router.put("/admin/subscription-plans/{plan_id}", response_model=PlanRead)
def replace_plan(plan_id: Id, body: PlanWrite, response: Response, db: Db, admin_id: Admin, request_id: AuditRequestId):
    with subscription_errors(db, response):
        return update_plan(db, plan_id, body.model_dump(), admin_id, request_id)


@router.patch("/admin/subscription-plans/{plan_id}/status", response_model=PlanRead)
def set_plan_status(plan_id: Id, body: PlanStatus, response: Response, db: Db, admin_id: Admin, request_id: AuditRequestId):
    with subscription_errors(db, response):
        return update_plan(db, plan_id, body.model_dump(), admin_id, request_id)


@router.get("/admin/vendor-subscriptions", response_model=SubscriptionPage)
def admin_subscriptions(
    response: Response, db: Db, _: Admin, vendor_id: OptionalId = None, plan_id: OptionalId = None,
    status: SubscriptionStatus | None = None, offset: Offset = 0, limit: Limit = 25,
):
    with subscription_errors(db, response):
        return list_subscriptions(db, vendor_id=vendor_id, plan_id=plan_id, status=status, offset=offset, limit=limit)


@router.get("/vendors/{vendor_id}/subscription-plans", response_model=PlanPage)
def vendor_plans(vendor_id: Id, response: Response, db: Db, actor: VendorActor,
                 offset: Offset = 0, limit: Limit = 25):
    with subscription_errors(db, response):
        resource_vendor(db, actor["user_id"], vendor_id, STAFF_MANAGERS)
        return list_plans(db, True, offset, limit)


@router.get("/vendors/{vendor_id}/subscriptions", response_model=SubscriptionPage)
def vendor_subscriptions(
    vendor_id: Id, response: Response, db: Db, actor: VendorActor,
    status: SubscriptionStatus | None = None, offset: Offset = 0, limit: Limit = 25,
):
    with subscription_errors(db, response):
        resource_vendor(db, actor["user_id"], vendor_id, STAFF_MANAGERS)
        return list_subscriptions(db, vendor_id=vendor_id, plan_id=None, status=status, offset=offset, limit=limit)


@router.get("/vendors/{vendor_id}/subscription-usage", response_model=SubscriptionUsage)
def vendor_subscription_usage(vendor_id: Id, response: Response, db: Db, actor: VendorActor):
    with subscription_errors(db, response):
        resource_vendor(db, actor["user_id"], vendor_id, STAFF_MANAGERS)
        return read_subscription_usage(db, vendor_id)


@router.post(
    "/vendors/{vendor_id}/subscriptions", response_model=SubscriptionRead, status_code=201,
    responses={200: {"model": SubscriptionRead, "description": "Aynı açık abonelik"}},
)
def add_subscription(vendor_id: Id, body: SubscriptionCreate, response: Response, db: Db, actor: VendorActor):
    with subscription_errors(db, response):
        subscription, created = start_subscription(db, actor["user_id"], vendor_id, body)
    if not created:
        response.status_code = 200
    return subscription


@router.post("/vendors/{vendor_id}/subscriptions/{subscription_id}/cancel", response_model=SubscriptionRead)
def end_subscription(
    vendor_id: Id, subscription_id: Id, body: SubscriptionCancel, response: Response, db: Db, actor: VendorActor,
):
    with subscription_errors(db, response):
        return cancel_subscription(db, actor["user_id"], vendor_id, subscription_id, at_period_end=body.at_period_end)
