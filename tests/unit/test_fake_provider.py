"""T01: deterministic adapter behavior, safe errors, and strict model contracts."""

import socket
import time
from typing import NoReturn

import pytest
from pydantic import ValidationError

from backend.app.adapters.base import (
    ModelAdapter,
    ModelAdapterError,
    ModelConfigurationError,
    ModelInvalidResponseError,
    ModelProviderError,
    ModelRequest,
    ModelResponse,
    ModelTimeoutError,
    TokenUsage,
)
from backend.app.adapters.fake import FakeProvider


def _forbidden(*args: object, **kwargs: object) -> NoReturn:
    pytest.fail("The Fake Provider must not use the network or sleep.")


def test_echo_is_deterministic_and_has_no_external_io(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(socket, "socket", _forbidden)
    monkeypatch.setattr(socket, "getaddrinfo", _forbidden)
    monkeypatch.setattr(time, "sleep", _forbidden)
    adapter: ModelAdapter = FakeProvider()
    request = ModelRequest(model_name="echo", input={"question": "測試", "values": [1, True, None]})
    first = adapter.invoke(request)

    assert adapter.invoke(request) == first == FakeProvider().invoke(request)
    assert first.output == request.input
    assert first.latency_ms == 1
    assert first.finish_reason == "stop"
    assert first.usage == TokenUsage(input_tokens=1, output_tokens=1, total_tokens=2)
    assert ModelResponse.model_validate_json(first.model_dump_json()) == first
    assert adapter.invoke(ModelRequest(model_name="echo", input=["a different answer"])).output == [
        "a different answer"
    ]


def test_unknown_fixture_is_a_configuration_error() -> None:
    provider = FakeProvider()
    request = ModelRequest(model_name="missing-fixture", input=None)
    assert not provider.supports(request.model_name)
    with pytest.raises(ModelConfigurationError, match="unsupported"):
        provider.invoke(request)


def test_usage_missing_is_distinct_from_measured_zero() -> None:
    response = {"output": None, "latency_ms": 0, "finish_reason": "stop"}
    provider = FakeProvider(
        {
            "missing": lambda _: response,
            "explicit-null": lambda _: response | {"usage": None},
            "zero": lambda _: (
                response | {"usage": {"input_tokens": 0, "output_tokens": 0, "total_tokens": 0}}
            ),
        }
    )

    for fixture in ("missing", "explicit-null"):
        unknown = provider.invoke(ModelRequest(model_name=fixture, input=None))
        assert unknown.usage is None
        assert unknown.model_dump(mode="json")["usage"] is None
    assert provider.invoke(ModelRequest(model_name="zero", input=None)).usage == TokenUsage(
        input_tokens=0, output_tokens=0, total_tokens=0
    )
    with pytest.raises(ModelConfigurationError):
        FakeProvider().invoke(ModelRequest(model_name="missing", input=None))


@pytest.mark.parametrize(
    ("cause", "expected"), [(TimeoutError, ModelTimeoutError), (RuntimeError, ModelProviderError)]
)
def test_fixture_failures_are_distinct_and_safe(
    cause: type[Exception], expected: type[ModelAdapterError], caplog: pytest.LogCaptureFixture
) -> None:
    secret = "PRIVATE_TEST_TOKEN_AND_CONTENT"

    def fail(request: ModelRequest) -> NoReturn:
        raise cause(str(request.input))

    provider = FakeProvider({"failure": fail})
    request = ModelRequest(model_name="failure", input=secret, request_id="test-42")
    with pytest.raises(expected) as caught:
        provider.invoke(request)
    assert caught.value.__suppress_context__
    assert secret not in str(caught.value)
    assert secret not in repr(request)
    assert secret not in caplog.text


@pytest.mark.parametrize(
    "overrides",
    [
        {"latency_ms": -1},
        {"latency_ms": True},
        {"finish_reason": "unknown"},
        {"output": object()},
        {"output": [float("inf")]},
        {"usage": {"input_tokens": 0, "output_tokens": 0, "total_tokens": -1}},
        {"usage": {"input_tokens": "0", "output_tokens": 0, "total_tokens": 0}},
        {"credential_ref": "TEST_SECRET"},
    ],
)
def test_rejects_malformed_fixture_responses(overrides: dict[str, object]) -> None:
    response = {"output": "answer", "latency_ms": 0, "finish_reason": "stop"}
    provider = FakeProvider({"malformed": lambda _: response | overrides})
    with pytest.raises(ModelInvalidResponseError) as caught:
        provider.invoke(ModelRequest(model_name="malformed", input=None))
    assert "TEST_SECRET" not in str(caught.value)


def test_revalidates_preconstructed_fixture_response_and_usage() -> None:
    raw = ModelResponse.model_construct(
        output="hello",
        latency_ms=0,
        usage=TokenUsage.model_construct(input_tokens=-1, output_tokens=1, total_tokens=0),
        finish_reason="stop",
    )
    provider = FakeProvider({"invalid": lambda _: raw})
    with pytest.raises(ModelInvalidResponseError):
        provider.invoke(ModelRequest(model_name="invalid", input=None))


@pytest.mark.parametrize(
    "overrides",
    [
        {"model_name": 1},
        {"input": {"nested": [float("nan")]}},
        {"request_id": "invalid\nheader"},
        {"request_id": "a" * 129},
        {"api_key": "TEST_SECRET"},
        {"database_url": "TEST_SECRET"},
    ],
)
def test_rejects_malformed_adapter_requests(overrides: dict[str, object]) -> None:
    payload = {"model_name": "echo", "input": "hello"}
    with pytest.raises(ValidationError) as caught:
        ModelRequest.model_validate(payload | overrides)
    assert "TEST_SECRET" not in str(caught.value)


def test_success_does_not_log_input_or_output(caplog: pytest.LogCaptureFixture) -> None:
    request = ModelRequest(model_name="echo", input="PRIVATE_TEST_CONTENT")
    with caplog.at_level("DEBUG"):
        response = FakeProvider().invoke(request)
    assert "PRIVATE_TEST_CONTENT" not in repr(response)
    assert "PRIVATE_TEST_CONTENT" not in caplog.text
