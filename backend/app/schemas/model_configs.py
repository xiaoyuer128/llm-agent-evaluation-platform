"""Public model configuration schemas and Fake parameters."""

from datetime import UTC, datetime
from typing import Annotated, Literal
from uuid import UUID

from pydantic import (
    AwareDatetime,
    BaseModel,
    BeforeValidator,
    ConfigDict,
    Field,
    StringConstraints,
    field_validator,
)

from backend.app.schemas.datasets import Page

type ModelKind = Literal["llm", "agent"]
type ConfigKey = Annotated[str, StringConstraints(pattern=r"^[A-Za-z0-9_-]{1,64}$")]
type Identifier = Annotated[
    str, StringConstraints(strip_whitespace=True, min_length=1, max_length=128)
]


def _trim_string(value: object) -> object:
    return value.strip() if isinstance(value, str) else value


type FakeIdentifier = Annotated[Literal["fake"], BeforeValidator(_trim_string)]


class FakeParameters(BaseModel):
    model_config = ConfigDict(strict=True, extra="forbid", hide_input_in_errors=True)


class ModelConfigCreate(BaseModel):
    model_config = ConfigDict(strict=True, extra="forbid", hide_input_in_errors=True)

    config_key: ConfigKey
    kind: Literal["llm"]
    adapter_key: FakeIdentifier
    provider: FakeIdentifier
    model_name: Identifier
    provider_endpoint_ref: Identifier
    parameters: FakeParameters = Field(default_factory=FakeParameters)


class ModelConfigSummary(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    config_key: ConfigKey
    revision: Annotated[int, Field(gt=0)]
    kind: ModelKind
    provider: str
    model_name: str
    disabled_at: AwareDatetime | None

    @field_validator("disabled_at")
    @classmethod
    def _normalize_disabled_at(cls, value: datetime | None) -> datetime | None:
        return value.astimezone(UTC) if value is not None else None


class ModelConfigPage(Page[ModelConfigSummary]):
    pass
