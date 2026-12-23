"""Local account password and high-entropy session credential primitives."""

import hmac
import re
from datetime import timedelta
from functools import lru_cache
from hashlib import sha256
from secrets import token_urlsafe
from typing import Literal

from argon2 import PasswordHasher
from argon2.exceptions import InvalidHashError, VerificationError

type Role = Literal["viewer", "operator", "admin"]

SESSION_COOKIE = "eval_session"
CSRF_COOKIE = "eval_csrf"
SESSION_LIFETIME = timedelta(hours=12)
LOGIN_WINDOW = timedelta(minutes=15)
LOGIN_LIMITS = {"origin": 30, "login": 5}

# OWASP minimum Argon2id profile for password storage.
_hasher = PasswordHasher(time_cost=2, memory_cost=19456, parallelism=1)
_token_format = re.compile(r"[A-Za-z0-9_-]{43}")


def normalize_login_name(value: str) -> str:
    normalized = value.strip().lower()
    if not 1 <= len(normalized) <= 64 or not normalized.isprintable():
        raise ValueError("login_name must contain 1 to 64 printable characters")
    return normalized


def hash_password(password: str) -> str:
    if not 15 <= len(password) <= 1024 or not password.strip():
        raise ValueError("password must contain 15 to 1024 characters")
    return _hasher.hash(password)


@lru_cache(maxsize=1)
def _dummy_hash() -> str:
    return _hasher.hash(token_urlsafe(32))


def verify_password(password: str, password_hash: str | None) -> bool:
    padding_hash = _dummy_hash()
    try:
        _hasher.verify(password_hash if password_hash is not None else padding_hash, password)
    except (InvalidHashError, VerificationError):
        return False
    return password_hash is not None


def new_token() -> str:
    return token_urlsafe(32)


def token_digest(value: str | None) -> bytes | None:
    if value is None or _token_format.fullmatch(value) is None:
        return None
    return sha256(value.encode("ascii")).digest()


def valid_csrf(cookie: str | None, header: str | None, expected: bytes) -> bool:
    cookie_digest = token_digest(cookie)
    header_digest = token_digest(header)
    return (
        cookie_digest is not None
        and header_digest is not None
        and hmac.compare_digest(cookie_digest, header_digest)
        and hmac.compare_digest(cookie_digest, expected)
    )
