"""Password hashing and Pydantic validation."""

from __future__ import annotations

import logging
import re
from dataclasses import dataclass

from pydantic import BaseModel, Field, field_validator

logger = logging.getLogger(__name__)

_HAS_ARGON2 = False
_HAS_BCRYPT = False

try:
    from argon2 import PasswordHasher
    from argon2.exceptions import VerificationError, VerifyMismatchError

    _HAS_ARGON2 = True
except ImportError:
    PasswordHasher = None  # type: ignore
    VerificationError = Exception  # type: ignore
    VerifyMismatchError = Exception  # type: ignore

try:
    import bcrypt

    _HAS_BCRYPT = True
except ImportError:
    bcrypt = None  # type: ignore

_argon2_hasher = PasswordHasher() if _HAS_ARGON2 else None

SYMBOL_PATTERN = re.compile(r"[!@#$%^&*()_+\-=\[\]{};':\"\\|,.<>/?`~]")
UPPER_PATTERN = re.compile(r"[A-Z]")
LOWER_PATTERN = re.compile(r"[a-z]")
DIGIT_PATTERN = re.compile(r"\d")


def validate_password_strength(password: str) -> tuple[bool, str]:
    """Validate password policy; returns (is_valid, error_message)."""
    from pydantic import ValidationError

    try:
        PasswordPolicy(password=password.strip() if isinstance(password, str) else password)
        return True, ""
    except ValidationError as exc:
        messages = [e.get("msg", str(e)) for e in exc.errors()]
        return False, "; ".join(messages)
    except ValueError as exc:
        return False, str(exc)


class PasswordPolicy(BaseModel):
    password: str = Field(min_length=8)

    @field_validator("password", mode="before")
    @classmethod
    def strip_password(cls, v: str) -> str:
        if isinstance(v, str):
            return v.strip()
        return v

    @field_validator("password")
    @classmethod
    def validate_strength(cls, v: str) -> str:
        errors: list[str] = []
        if len(v) < 8:
            errors.append("Password must be at least 8 characters")
        if not UPPER_PATTERN.search(v):
            errors.append("Password must contain an uppercase letter")
        if not LOWER_PATTERN.search(v):
            errors.append("Password must contain a lowercase letter")
        if not DIGIT_PATTERN.search(v):
            errors.append("Password must contain a number")
        if not SYMBOL_PATTERN.search(v):
            errors.append("Password must contain a symbol")
        if errors:
            raise ValueError("; ".join(errors))
        return v


class UsernamePolicy(BaseModel):
    username: str = Field(min_length=1, max_length=100)

    @field_validator("username", mode="before")
    @classmethod
    def strip_username(cls, v: str) -> str:
        if isinstance(v, str):
            return v.strip()
        return v


@dataclass(frozen=True)
class HashResult:
    hash_value: str
    salt: str
    algorithm: str


def hash_password(plain_password: str) -> HashResult:
    if _HAS_ARGON2 and _argon2_hasher is not None:
        hashed = _argon2_hasher.hash(plain_password)
        return HashResult(hash_value=hashed, salt="", algorithm="argon2")

    if _HAS_BCRYPT and bcrypt is not None:
        salt = bcrypt.gensalt()
        hashed = bcrypt.hashpw(plain_password.encode("utf-8"), salt)
        return HashResult(
            hash_value=hashed.decode("utf-8"),
            salt=salt.decode("utf-8"),
            algorithm="bcrypt",
        )

    raise RuntimeError("No password hashing library available (install argon2-cffi or bcrypt)")


def verify_password(plain_password: str, hash_value: str, algorithm: str, salt: str = "") -> bool:
    if not plain_password or not hash_value:
        return False

    hash_value = hash_value.strip()
    algorithm = (algorithm or "").strip().lower()

    if algorithm == "argon2" and _HAS_ARGON2 and _argon2_hasher is not None:
        if not hash_value.startswith("$argon2"):
            logger.error(
                "Invalid argon2 hash format (len=%s, prefix=%r)",
                len(hash_value),
                hash_value[:16],
            )
            return False
        try:
            _argon2_hasher.verify(hash_value, plain_password)
            return True
        except VerifyMismatchError:
            return False
        except VerificationError as exc:
            logger.warning("Argon2 verification error: %s", exc)
            return False
        except Exception as exc:
            logger.error(
                "Unexpected password verification error (hash_len=%s): %s",
                len(hash_value),
                exc,
            )
            return False

    if algorithm == "bcrypt" and _HAS_BCRYPT and bcrypt is not None:
        try:
            return bcrypt.checkpw(
                plain_password.encode("utf-8"), hash_value.encode("utf-8")
            )
        except (ValueError, TypeError) as exc:
            logger.warning("Bcrypt verification error: %s", exc)
            return False

    logger.error("Cannot verify password: unsupported algorithm %s", algorithm)
    return False


def login_audit_message(role_name: str) -> str:
    """Return role-specific login audit description."""
    role = (role_name or "").lower()
    if role == "admin":
        return "Admin Logged In"
    if role == "standard":
        return "User Logged In"
    if role == "bootstrap":
        return "Bootstrap User Logged In"
    return "User Logged In"
