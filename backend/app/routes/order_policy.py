from typing import Literal

from fastapi import APIRouter, Depends, HTTPException, Response
from pydantic import BaseModel, ConfigDict, Field
from sqlalchemy.orm import Session

from app.auth.dependencies import require_role
from app.database import get_db
from app.services import order_policy_service as policy


router = APIRouter(prefix="/api/orders", tags=["Order policies"])


class TermsInput(BaseModel):
    model_config = ConfigDict(extra="forbid")

    version: str = Field(min_length=1, max_length=30)


class PhotoConsentInput(TermsInput):
    decision: Literal["granted", "withdrawn"]


def resolve_order(session: Session, order_id: int, actor: dict, *, lock: bool = False):
    try:
        return policy.customer_order(session, order_id, actor["user_id"], lock=lock)
    except LookupError as error:
        raise HTTPException(404, detail=str(error)) from error
    except PermissionError as error:
        raise HTTPException(403, detail=str(error)) from error


@router.get("/{order_id}/policies")
def read_policies(order_id: int, response: Response, actor: dict = Depends(require_role("customer")),
                  session: Session = Depends(get_db)):
    order = resolve_order(session, order_id, actor)
    response.headers["Cache-Control"] = "no-store"
    accepted = policy.accepted_terms(session, order)
    return {
        "terms": {"version": accepted.terms_version if accepted else policy.POLICY_VERSION,
                  "text": accepted.terms_text if accepted else policy.TERMS_TEXT,
                  "accepted": accepted is not None, "accepted_at": accepted.accepted_at if accepted else None},
        "photo_storage": {"version": policy.POLICY_VERSION, "text": policy.PHOTO_STORAGE_TEXT,
                          "decision": policy.photo_storage_consent(session, order)},
        "ai_analysis": {"version": policy.POLICY_VERSION, "text": policy.AI_ANALYSIS_TEXT,
                        "decision": policy.media_consent(session, order, "ai_analysis")},
    }


@router.put("/{order_id}/terms-acceptance", status_code=204)
def accept_terms(order_id: int, body: TermsInput, actor: dict = Depends(require_role("customer")),
                 session: Session = Depends(get_db)):
    order = resolve_order(session, order_id, actor, lock=True)
    try:
        policy.accept_terms(session, order, body.version)
        session.commit()
    except ValueError as error:
        session.rollback()
        raise HTTPException(409, detail=str(error)) from error


@router.put("/{order_id}/photo-consent", status_code=204)
def set_photo_consent(order_id: int, body: PhotoConsentInput, actor: dict = Depends(require_role("customer")),
                      session: Session = Depends(get_db)):
    save_media_consent(session, order_id, body, actor, "photo_storage")


@router.put("/{order_id}/ai-consent", status_code=204)
def set_ai_consent(order_id: int, body: PhotoConsentInput, actor: dict = Depends(require_role("customer")),
                   session: Session = Depends(get_db)):
    save_media_consent(session, order_id, body, actor, "ai_analysis")


def save_media_consent(session: Session, order_id: int, body: PhotoConsentInput, actor: dict, consent_type: str):
    order = resolve_order(session, order_id, actor, lock=True)
    try:
        policy.record_media_consent(session, order, consent_type, body.version, body.decision)
        session.commit()
    except ValueError as error:
        session.rollback()
        raise HTTPException(409, detail=str(error)) from error
