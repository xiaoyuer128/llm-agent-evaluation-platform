"""Dataset API and JSONL contracts."""

import re
from datetime import UTC, datetime
from decimal import Decimal, InvalidOperation
from typing import Annotated, Literal, Self
from uuid import UUID

from pydantic import (
    AfterValidator,
    AwareDatetime,
    BaseModel,
    ConfigDict,
    Field,
    JsonValue,
    StringConstraints,
    field_validator,
    model_validator,
)

type DatasetKind = Literal["llm", "agent"]
type VersionStatus = Literal["draft", "published"]


def _postgres_text(value: str) -> str:
    if "\x00" in value:
        raise ValueError("Text contains an unsupported character")
    value.encode("utf-8")
    return value


type Nonblank = Annotated[str, StringConstraints(min_length=1), AfterValidator(_postgres_text)]


class StrictInput(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True, str_strip_whitespace=True)


class DatasetCreate(StrictInput):
    name: Annotated[Nonblank, Field(max_length=120)]
    kind: DatasetKind
    description: Annotated[str, Field(max_length=2000), AfterValidator(_postgres_text)] = ""

    @field_validator("kind", mode="before")
    @classmethod
    def strip_kind(cls, value: object) -> object:
        return value.strip() if isinstance(value, str) else value


class EmptyBody(StrictInput):
    """An explicitly supplied action body has no fields."""


def _utc(value: datetime) -> datetime:
    return value.astimezone(UTC)


type UtcTime = Annotated[AwareDatetime, AfterValidator(_utc)]


class DatasetSummary(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    name: str
    kind: DatasetKind
    description: str
    created_at: UtcTime
    archived_at: UtcTime | None


class VersionSummary(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    dataset_id: UUID
    version_no: int
    status: VersionStatus
    item_count: int
    checksum: str | None
    published_at: UtcTime | None


class Page[T](BaseModel):
    items: list[T]
    next_cursor: str | None


class ImportSummary(BaseModel):
    version_id: UUID
    dry_run: bool
    valid_count: int
    inserted_count: int
    item_count: int


class ImportIssue(BaseModel):
    line: int
    field: str
    reason: str


def _decimal_text(value: str) -> str:
    if not re.fullmatch(r"[+-]?(?:[0-9]+(?:\.[0-9]*)?|\.[0-9]+)(?:[eE][+-]?[0-9]+)?", value):
        raise ValueError("Expected a decimal string")
    try:
        Decimal(value)
    except InvalidOperation:
        raise ValueError("Expected a decimal string") from None
    return value


def _nonnegative(value: str) -> str:
    if Decimal(value) < 0:
        raise ValueError("Tolerance must be nonnegative")
    return value


type DecimalText = Annotated[str, AfterValidator(_decimal_text)]
type ToleranceText = Annotated[DecimalText, AfterValidator(_nonnegative)]


class NumericExpectation(StrictInput):
    value: DecimalText
    abs_tol: ToleranceText = "0"
    rel_tol: ToleranceText = "0"


class JSONExpectation(StrictInput):
    value: JsonValue


class LLMExpectation(StrictInput):
    accepted_answers: Annotated[list[Nonblank], Field(min_length=1)] | None = None
    numeric: NumericExpectation | None = None
    json_rule: JSONExpectation | None = Field(default=None, alias="json")

    @model_validator(mode="after")
    def require_expectations(self) -> Self:
        if not self.model_fields_set:
            raise ValueError("At least one supported expectation is required")
        if any(getattr(self, field) is None for field in self.model_fields_set):
            raise ValueError("An explicit expectation cannot be null")
        return self


class LLMInput(StrictInput):
    question: Nonblank


class AgentInput(StrictInput):
    task: Nonblank
    fixture_key: Nonblank


class AgentExpectation(StrictInput):
    completion_assertions: list[JsonValue]
    allowed_tool_paths: list[JsonValue]


class SampleFields(StrictInput):
    case_key: Annotated[Nonblank, Field(max_length=128)]
    tags: Annotated[list[Annotated[Nonblank, Field(max_length=64)]], Field(max_length=20)] = Field(
        default_factory=list
    )


class LLMSample(SampleFields):
    input: LLMInput
    expectation: LLMExpectation


class AgentSample(SampleFields):
    input: AgentInput
    expectation: AgentExpectation
