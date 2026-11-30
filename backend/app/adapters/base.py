"""Synchronous, provider-independent model contracts."""

from json import dumps
from typing import Annotated, Literal, Protocol

from pydantic import AfterValidator, BaseModel, ConfigDict, Field, JsonValue, StringConstraints


def _validate_json(value: JsonValue) -> JsonValue:
    # JSON does not permit NaN or Infinity, including inside arrays and objects.
    dumps(value, allow_nan=False)
    return value


type ModelValue = Annotated[JsonValue, AfterValidator(_validate_json)]
type ModelName = Annotated[str, StringConstraints(min_length=1, max_length=128)]
type RequestId = Annotated[str, StringConstraints(pattern=r"^[A-Za-z0-9._:-]{1,128}$")]
type NonnegativeInt = Annotated[int, Field(ge=0)]
type FinishReason = Literal["stop", "length", "content_filter", "tool_calls", "other"]


class ModelRequest(BaseModel):
    model_config = ConfigDict(strict=True, extra="forbid", hide_input_in_errors=True)

    model_name: ModelName
    input: ModelValue = Field(repr=False)
    request_id: RequestId | None = None


class TokenUsage(BaseModel):
    model_config = ConfigDict(
        strict=True, extra="forbid", hide_input_in_errors=True, revalidate_instances="always"
    )

    input_tokens: NonnegativeInt
    output_tokens: NonnegativeInt
    total_tokens: NonnegativeInt


class ModelResponse(BaseModel):
    model_config = ConfigDict(
        strict=True, extra="forbid", hide_input_in_errors=True, revalidate_instances="always"
    )

    output: ModelValue = Field(repr=False)
    latency_ms: NonnegativeInt
    usage: TokenUsage | None = None
    finish_reason: FinishReason


class ModelAdapterError(Exception):
    """A model failure with a fixed, safe diagnostic and a stable category."""

    message = "Model adapter failed"

    def __init__(self) -> None:
        super().__init__(self.message)


class ModelConfigurationError(ModelAdapterError):
    message = "Model adapter configuration is unsupported"


class ModelTimeoutError(ModelAdapterError):
    message = "Model invocation timed out"


class ModelProviderError(ModelAdapterError):
    message = "Model provider failed"


class ModelInvalidResponseError(ModelAdapterError):
    message = "Model provider returned an invalid response"


class ModelAdapter(Protocol):
    def invoke(self, request: ModelRequest) -> ModelResponse: ...
