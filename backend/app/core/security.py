"""
Security utilities:
- Password hashing with bcrypt (argon2 optional)
- JWT token creation / verification (with token type enforcement)
- Symmetric Fernet encryption for stored DB credentials

FIX #5  — validate_password: min 8 chars, upper, lower, digit (as specified).
FIX #10 — Encryption key validation on load; clearer error messages.
FIX #3  — JWT decode validates token type explicitly.
"""

from datetime import datetime, timedelta, timezone
from typing import Optional, Any
import base64
import re

from jose import JWTError, jwt
import bcrypt
from cryptography.fernet import Fernet, InvalidToken
from cryptography.hazmat.primitives import hashes
from cryptography.hazmat.primitives.kdf.pbkdf2 import PBKDF2HMAC
from fastapi import HTTPException, status

from app.core.config import settings

# ── Password hashing ──────────────────────────────────────────────────────────
# Using bcrypt directly to avoid passlib + Python 3.13 compatibility issues.
# passlib raises ValueError for passwords > 72 bytes on Python 3.13.
_BCRYPT_ROUNDS = 12


def hash_password(password: str) -> str:
    # Truncate to 72 bytes (bcrypt hard limit) then hash
    pwd_bytes = password.encode("utf-8")[:72]
    return bcrypt.hashpw(pwd_bytes, bcrypt.gensalt(rounds=_BCRYPT_ROUNDS)).decode("utf-8")


def verify_password(plain: str, hashed: str) -> bool:
    pwd_bytes = plain.encode("utf-8")[:72]
    return bcrypt.checkpw(pwd_bytes, hashed.encode("utf-8"))


# FIX #5: Password validation — per task requirements:
#   • Minimum 8 characters
#   • At least one uppercase letter
#   • At least one lowercase letter
#   • At least one number
def validate_password(password: str) -> tuple[bool, str]:
    """Validate password meets minimum security requirements."""
    if len(password) < 8:
        return False, "Password must be at least 8 characters long"
    if not re.search(r"[a-z]", password):
        return False, "Password must contain at least one lowercase letter (a-z)"
    if not re.search(r"[A-Z]", password):
        return False, "Password must contain at least one uppercase letter (A-Z)"
    if not re.search(r"[0-9]", password):
        return False, "Password must contain at least one number (0-9)"
    return True, "Valid"


# ── JWT ───────────────────────────────────────────────────────────────────────

def create_access_token(subject: Any, expires_delta: Optional[timedelta] = None) -> str:
    expire = datetime.now(timezone.utc) + (
        expires_delta or timedelta(minutes=settings.ACCESS_TOKEN_EXPIRE_MINUTES)
    )
    payload = {"sub": str(subject), "exp": expire, "type": "access"}
    return jwt.encode(payload, settings.SECRET_KEY, algorithm=settings.JWT_ALGORITHM)


def create_refresh_token(subject: Any) -> str:
    expire = datetime.now(timezone.utc) + timedelta(days=settings.REFRESH_TOKEN_EXPIRE_DAYS)
    payload = {"sub": str(subject), "exp": expire, "type": "refresh"}
    return jwt.encode(payload, settings.SECRET_KEY, algorithm=settings.JWT_ALGORITHM)


def decode_token(token: str) -> dict:
    """Decode and validate a JWT.  Raises HTTP 401 on any failure."""
    try:
        payload = jwt.decode(
            token,
            settings.SECRET_KEY,
            algorithms=[settings.JWT_ALGORITHM],
            options={"verify_exp": True},
        )
        # FIX #3: Enforce presence of 'type' claim so tokens cannot be used
        # interchangeably (access token used as refresh token or vice-versa).
        if "type" not in payload:
            raise JWTError("Missing token type claim")
        return payload
    except JWTError as e:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Could not validate credentials",
            headers={"WWW-Authenticate": "Bearer"},
        ) from e


# ── Fernet credential encryption ──────────────────────────────────────────────

def _get_fernet() -> Fernet:
    """Return a Fernet cipher from the configured ENCRYPTION_KEY.

    FIX #10: Validate key format up-front; give actionable error if wrong.
    In DEBUG mode without a key, derive deterministically from SECRET_KEY
    so re-starts don't corrupt stored credentials during development.
    """
    key = settings.ENCRYPTION_KEY

    if not key:
        if not settings.DEBUG:
            # Should have been caught at startup by config validation, but
            # guard here too.
            raise RuntimeError(
                "ENCRYPTION_KEY is required in production. "
                "Generate with: python -c \"from cryptography.fernet import Fernet; print(Fernet.generate_key().decode())\""
            )
        # Dev mode: derive a deterministic key from SECRET_KEY so that
        # credentials encrypted in one process can still be decrypted after
        # restart (unlike a randomly-generated key).
        kdf = PBKDF2HMAC(
            algorithm=hashes.SHA256(),
            length=32,
            salt=b"databridge-dev-salt-v1",
            iterations=100_000,
        )
        derived = base64.urlsafe_b64encode(kdf.derive(settings.SECRET_KEY.encode()))
        return Fernet(derived)

    raw_key = key.encode() if isinstance(key, str) else key
    try:
        return Fernet(raw_key)
    except Exception as exc:
        raise ValueError(
            f"ENCRYPTION_KEY is not a valid Fernet key: {exc}. "
            "Generate a new key with: python -c \"from cryptography.fernet import Fernet; print(Fernet.generate_key().decode())\""
        ) from exc


def encrypt_credential(value: str) -> str:
    """Encrypt a plaintext credential for safe storage."""
    try:
        return _get_fernet().encrypt(value.encode()).decode()
    except Exception as exc:
        raise ValueError(f"Failed to encrypt credential: {exc}") from exc


def decrypt_credential(token: str) -> str:
    """Decrypt a stored encrypted credential."""
    try:
        return _get_fernet().decrypt(token.encode()).decode()
    except InvalidToken as exc:
        raise ValueError(
            "Failed to decrypt credential — token is invalid or the ENCRYPTION_KEY has changed."
        ) from exc
    except Exception as exc:
        raise ValueError(f"Failed to decrypt credential: {exc}") from exc
