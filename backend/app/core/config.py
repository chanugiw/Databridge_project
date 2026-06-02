"""
Application configuration using Pydantic Settings.
Values are read from environment variables / .env file.

SECURITY RULES:
  - SECRET_KEY and ENCRYPTION_KEY MUST be set in .env — never auto-generated at runtime.
  - Auto-generation is intentionally removed to prevent token invalidation on restart.
"""

import os
import sys
from pydantic_settings import BaseSettings
from typing import List, Any
from pydantic import field_validator


class Settings(BaseSettings):
    # ── App ──────────────────────────────────────────────────────────────────
    APP_NAME: str = "DataBridge"
    DEBUG: bool = False

    # ── Internal database (stores users, connections, transfer jobs) ─────────
    DATABASE_URL: str = "sqlite+aiosqlite:///./databridge.db"

    # ── JWT ──────────────────────────────────────────────────────────────────
    # FIX #1: SECRET_KEY is loaded ONLY from env / .env — NEVER auto-generated.
    # If missing in non-DEBUG mode the app refuses to start rather than silently
    # producing an insecure, ephemeral key.
    SECRET_KEY: str = ""
    JWT_ALGORITHM: str = "HS256"
    ACCESS_TOKEN_EXPIRE_MINUTES: int = 60
    REFRESH_TOKEN_EXPIRE_DAYS: int = 7

    # ── Credential encryption ────────────────────────────────────────────────
    # FIX #1 (continued): same rule — must be set explicitly.
    ENCRYPTION_KEY: str = ""

    # ── CORS ─────────────────────────────────────────────────────────────────
    ALLOWED_ORIGINS: Any = [
        "http://localhost:3000",
        "http://localhost:5173",
        "http://127.0.0.1:3000",
        "http://127.0.0.1:5173",
    ]

    @field_validator("ALLOWED_ORIGINS", mode="before")
    @classmethod
    def parse_allowed_origins(cls, v: Any) -> List[str]:
        if isinstance(v, str):
            if v.startswith("[") and v.endswith("]"):
                try:
                    import json
                    return json.loads(v)
                except Exception:
                    pass
            return [x.strip() for x in v.split(",") if x.strip()]
        return v

    # ── Transfer settings ─────────────────────────────────────────────────────
    MAX_PREVIEW_ROWS: int = 100
    MAX_TRANSFER_BATCH_SIZE: int = 1000
    # FIX #9: Honour the env-configured timeout (was ignored before).
    TRANSFER_TIMEOUT_SECONDS: int = 300

    # ── Rate limiting ─────────────────────────────────────────────────────────
    RATE_LIMIT_PER_MINUTE: int = 100
    AUTH_RATE_LIMIT_PER_MINUTE: int = 10  # Stricter on auth endpoints

    def model_post_init(self, __context: Any) -> None:
        """Validate required secrets after construction."""
        if not self.SECRET_KEY:
            if not self.DEBUG:
                print(
                    "[FATAL] SECRET_KEY is not set. "
                    "Generate one with:  python -c \"import secrets; print(secrets.token_urlsafe(32))\""
                    "  and add it to your .env file.",
                    file=sys.stderr,
                )
                sys.exit(1)
            else:
                # Development convenience — warn loudly but continue.
                import logging
                logging.warning(
                    "[SECURITY WARNING] SECRET_KEY not set. "
                    "Using a HARD-CODED dev key — never use this in production!"
                )
                # Use a fixed dev key so tokens survive restarts in dev mode.
                # (Still insecure for prod, but at least deterministic.)
                object.__setattr__(self, "SECRET_KEY", "DEV-ONLY-DO-NOT-USE-IN-PRODUCTION-abc123")

        if not self.ENCRYPTION_KEY and not self.DEBUG:
            print(
                "[FATAL] ENCRYPTION_KEY is not set. "
                "Generate one with:  python -c \"from cryptography.fernet import Fernet; print(Fernet.generate_key().decode())\""
                "  and add it to your .env file.",
                file=sys.stderr,
            )
            sys.exit(1)

    class Config:
        env_file = ".env"
        case_sensitive = True
        extra = "ignore"


settings = Settings()
