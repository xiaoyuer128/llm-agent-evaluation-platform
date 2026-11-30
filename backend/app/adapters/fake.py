"""Registered, deterministic fixtures for local model evaluation."""

from collections.abc import Callable, Mapping
from types import MappingProxyType

from pydantic import ValidationError

from backend.app.adapters.base import (
    ModelAdapterError,
    ModelConfigurationError,
    ModelInvalidResponseError,
    ModelProviderError,
    ModelRequest,
    ModelResponse,
    ModelTimeoutError,
)

type FakeFixture = Callable[[ModelRequest], object]


def _echo(request: ModelRequest) -> object:
    return {
        "output": request.input,
        "latency_ms": 1,
        "usage": {"input_tokens": 1, "output_tokens": 1, "total_tokens": 2},
        "finish_reason": "stop",
    }


_FIXTURES: Mapping[str, FakeFixture] = MappingProxyType({"echo": _echo})


class FakeProvider:
    def __init__(self, fixtures: Mapping[str, FakeFixture] | None = None) -> None:
        self._fixtures = _FIXTURES if fixtures is None else MappingProxyType(dict(fixtures))

    def supports(self, model_name: str) -> bool:
        return model_name in self._fixtures

    def invoke(self, request: ModelRequest) -> ModelResponse:
        fixture = self._fixtures.get(request.model_name)
        if fixture is None:
            raise ModelConfigurationError
        try:
            result = fixture(request)
        except ModelAdapterError:
            raise
        except TimeoutError:
            raise ModelTimeoutError from None
        except Exception:
            raise ModelProviderError from None

        try:
            return ModelResponse.model_validate(result)
        except ValidationError:
            raise ModelInvalidResponseError from None
