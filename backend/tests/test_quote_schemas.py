import pytest
from pydantic import ValidationError

from app.schemas.quote import QuoteCreate, QuoteDecisionCreate, QuoteItemCreate


def test_quote_revision_requires_a_reason():
    with pytest.raises(ValidationError):
        QuoteCreate.model_validate({
            "order_id": 1,
            "quote_type": "final",
            "previous_quote_id": 2,
        })


def test_quote_revision_accepts_a_reason():
    quote = QuoteCreate.model_validate({
        "order_id": 1,
        "quote_type": "final",
        "previous_quote_id": 2,
        "revision_reason": "Ölçü güncellendi",
    })
    assert quote.revision_reason == "Ölçü güncellendi"


def test_washing_quote_line_requires_area_pricing():
    with pytest.raises(ValidationError):
        QuoteItemCreate.model_validate({
            "line_type": "washing",
            "description": "Halı yıkama",
            "pricing_unit": "fixed",
            "quantity": 1,
            "unit_price": 10,
            "order_item_id": 1,
        })


def test_quote_fee_must_be_fixed_and_not_linked_to_a_carpet():
    with pytest.raises(ValidationError):
        QuoteItemCreate.model_validate({
            "line_type": "pickup_fee",
            "description": "Alım ücreti",
            "pricing_unit": "per_sqm",
            "quantity": 1,
            "unit_price": 10,
            "order_item_id": 1,
        })


def test_quote_decision_rejects_blank_reason():
    with pytest.raises(ValidationError):
        QuoteDecisionCreate.model_validate({"decision": "rejected", "reason": "  "})
