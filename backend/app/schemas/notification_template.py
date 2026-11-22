from datetime import datetime
from string import Template
from typing import Annotated, Literal

from pydantic import BaseModel, ConfigDict, Field, StrictBool, StringConstraints, field_validator, model_validator


NotificationType = Literal[
    "order_status", "appointment", "quote", "payment", "refund", "complaint", "review", "system",
]
Channel = Literal["in_app", "email", "sms", "push"]
TemplateKey = Annotated[str, StringConstraints(pattern=r"^[a-z][a-z0-9_]{1,79}$")]
Locale = Annotated[str, StringConstraints(pattern=r"^[a-z]{2}(-[A-Z]{2})?$")]
Title = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=200, pattern=r"^[^\x00]+$")]
Body = Annotated[str, StringConstraints(min_length=1, max_length=16000, pattern=r"^[^\x00]+$")]
ProviderReference = Annotated[
    str, StringConstraints(strip_whitespace=True, min_length=1, max_length=255, pattern=r"^[^\x00]+$"),
]
VariableName = Annotated[str, StringConstraints(pattern=r"^[a-zA-Z_][a-zA-Z_0-9]*$")]
VariableValue = Annotated[str, StringConstraints(max_length=500, pattern=r"^[^\x00]*$")]


class TemplateWrite(BaseModel):
    model_config = ConfigDict(extra="forbid")

    template_key: TemplateKey
    notification_type: NotificationType
    channel: Channel
    locale: Locale
    title_template: Title | None = None
    body_template: Body
    provider_template_reference: ProviderReference | None = None

    @field_validator("title_template", "body_template")
    @classmethod
    def validate_placeholder_syntax(cls, value: str | None) -> str | None:
        if value is None:
            return value
        if not value.strip():
            raise ValueError("Şablon metni boş olamaz.")
        if not Template(value).is_valid():
            raise ValueError("Değişken için $ad veya ${ad}, dolar işareti için $$ kullanın.")
        return value

    @model_validator(mode="after")
    def require_title(self):
        if self.channel != "sms" and self.title_template is None:
            raise ValueError("Bu bildirim kanalı için başlık gerekiyor.")
        return self


class TemplateCreate(TemplateWrite):
    locale: Locale = "tr-TR"
    is_active: StrictBool = True


class TemplateStatus(BaseModel):
    model_config = ConfigDict(extra="forbid")

    is_active: StrictBool


class TemplateRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    template_key: str
    notification_type: NotificationType
    channel: Channel
    locale: str
    title_template: str | None
    body_template: str
    provider_template_reference: str | None
    is_active: bool
    created_at: datetime
    updated_at: datetime


class TemplatePage(BaseModel):
    items: list[TemplateRead]
    has_more: bool


class TemplateQuery(BaseModel):
    template_key: TemplateKey | None = None
    notification_type: NotificationType | None = None
    channel: Channel | None = None
    locale: Locale | None = None
    is_active: bool | None = None
    offset: int = Field(default=0, ge=0, le=2**63 - 1)
    limit: int = Field(default=25, ge=1, le=100)


class TemplatePreviewRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    variables: dict[VariableName, VariableValue] = Field(default_factory=dict)


class TemplatePreview(BaseModel):
    title: str | None
    body: str
