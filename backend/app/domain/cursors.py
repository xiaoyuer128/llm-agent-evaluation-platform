"""Signed, canonically encoded keyset cursors."""

import base64
import binascii
import hmac
import json
from collections.abc import Sequence
from typing import Any


def _compact_json(value: Any) -> bytes:
    return json.dumps(value, separators=(",", ":"), ensure_ascii=True).encode("ascii")


def _sign(key: str, binding: Sequence[Any], data: bytes) -> bytes:
    return hmac.digest(key.encode("utf-8"), _compact_json(binding) + b"\0" + data, "sha256")


def _b64encode(data: bytes) -> str:
    return base64.urlsafe_b64encode(data).decode("ascii").rstrip("=")


def encode_cursor(key: str, binding: Sequence[Any], position: list[Any]) -> str:
    data = _compact_json([1, *position])
    return _b64encode(data + _sign(key, binding, data))


def decode_cursor(key: str, binding: Sequence[Any], cursor: str) -> list[Any]:
    try:
        if not cursor or len(cursor) > 512:
            raise ValueError
        decoded = base64.b64decode(cursor + "=" * (-len(cursor) % 4), altchars=b"-_", validate=True)
        data, signature = decoded[:-32], decoded[-32:]
        if _b64encode(decoded) != cursor or not hmac.compare_digest(
            signature, _sign(key, binding, data)
        ):
            raise ValueError
        payload = json.loads(data)
        if not isinstance(payload, list) or not payload or payload[0] != 1:
            raise ValueError
        return payload[1:]
    except (ValueError, binascii.Error):
        raise ValueError("Invalid signed cursor") from None
