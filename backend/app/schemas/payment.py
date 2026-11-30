from datetime import datetime
from decimal import Decimal
from typing import Annotated, Literal
from uuid import UUID

from pydantic import AwareDatetime, BaseModel, ConfigDict, Field, StringConstraints, model_validator


PaymentProvider = Annotated[
    str, StringConstraints(max_length=50, pattern=r"^[a-z][a-z0-9_]*$")
]
ProviderReference = Annotated[
    str, StringConstraints(max_length=255, pattern=r"^[!-~]+$")
]


class ProviderPaymentBinding(BaseModel):
    """Authenticated create/lookup response supplied by a private provider adapter."""

    model_config = ConfigDict(strict=True, extra="forbid", frozen=True)

    provider: PaymentProvider
    attempt_key: UUID
    provider_payment_id: ProviderReference


class VerifiedPaymentResult(ProviderPaymentBinding):
    """A normalized final result after the adapter authenticates the provider."""

    provider_event_id: ProviderReference
    status: Literal["succeeded", "failed", "cancelled"]
    amount: Annotated[Decimal, Field(gt=0, max_digits=20, decimal_places=2)]
    currency: Annotated[str, StringConstraints(pattern=r"^[A-Z]{3}$")]
    paid_at: AwareDatetime | None = None

    @model_validator(mode="after")
    def check_paid_at(self):
        if (self.status == "succeeded") != (self.paid_at is not None):
            raise ValueError("Tahsilat zamanı yalnızca başarılı ödemede zorunludur.")
        return self


class CustomerPaymentStatus(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    amount: Decimal
    currency: str
    status: Literal["pending", "processing", "succeeded", "failed", "cancelled"]
    paid_at: datetime | None


class DemoPaymentRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    idempotency_key: UUID
    outcome: Literal["succeeded", "failed"]
