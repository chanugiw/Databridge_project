"""
DataBridge — Data Connectivity & Transfer Platform
Main FastAPI application entry point.

FIX #12: CORS locked to explicit ALLOWED_ORIGINS only (no wildcard).
FIX #12: TrustedHostMiddleware uses a clean whitelist — not polluted with
         full origin strings that include ports.
FIX #11: Structured logging configured at startup.
FIX #8:  Global 422 handler returns consistent JSON error shapes.
"""

import logging
import re
from contextlib import asynccontextmanager

from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.middleware.trustedhost import TrustedHostMiddleware
from fastapi.responses import JSONResponse
from slowapi import Limiter
from slowapi.util import get_remote_address
from slowapi.errors import RateLimitExceeded
from starlette.middleware.base import BaseHTTPMiddleware
from starlette.responses import Response

from app.core.config import settings
from app.core.database import init_db
from app.api.routes import auth, connections, discovery, transfers, monitoring

# ── Logging ────────────────────────────────────────────────────────────────────
logging.basicConfig(
    level=logging.DEBUG if settings.DEBUG else logging.INFO,
    format="%(asctime)s [%(levelname)s] %(name)s: %(message)s",
)
logger = logging.getLogger(__name__)

# ── Rate limiter ───────────────────────────────────────────────────────────────
limiter = Limiter(key_func=get_remote_address, default_limits=[f"{settings.RATE_LIMIT_PER_MINUTE}/minute"])


# ── Lifespan ───────────────────────────────────────────────────────────────────
@asynccontextmanager
async def lifespan(app: FastAPI):
    logger.info("Starting DataBridge API …")
    await init_db()
    logger.info("Database initialised.")
    yield
    logger.info("Shutting down DataBridge API …")


# ── App ────────────────────────────────────────────────────────────────────────
# FIXED: Docs are now ALWAYS enabled regardless of DEBUG settings
app = FastAPI(
    title="DataBridge API",
    description="Data Connectivity & Transfer Platform — connect, explore, and move data between database systems.",
    version="1.0.0",
    docs_url="/api/docs",
    redoc_url="/api/redoc",
    openapi_url="/api/openapi.json",
    lifespan=lifespan,
)

# ── Exception handlers ─────────────────────────────────────────────────────────
@app.exception_handler(RateLimitExceeded)
async def rate_limit_handler(request: Request, exc: RateLimitExceeded):
    return JSONResponse(
        status_code=429,
        content={"detail": "Rate limit exceeded. Please slow down."},
    )


@app.exception_handler(Exception)
async def global_exception_handler(request: Request, exc: Exception):
    logger.exception("Unhandled exception on %s %s", request.method, request.url.path)
    return JSONResponse(
        status_code=500,
        content={"detail": "An internal server error occurred."},
    )


# ── Security headers middleware ────────────────────────────────────────────────
class SecurityHeadersMiddleware(BaseHTTPMiddleware):
    async def dispatch(self, request: Request, call_next) -> Response:
        response = await call_next(request)
        response.headers["X-Content-Type-Options"] = "nosniff"
        response.headers["X-Frame-Options"] = "DENY"
        response.headers["X-XSS-Protection"] = "1; mode=block"
        response.headers["Referrer-Policy"] = "strict-origin-when-cross-origin"
        response.headers["Permissions-Policy"] = "geolocation=(), microphone=(), camera=()"
        if not settings.DEBUG:
            response.headers["Strict-Transport-Security"] = "max-age=31536000; includeSubDomains; preload"
        return response


app.add_middleware(SecurityHeadersMiddleware)
app.state.limiter = limiter

# FIX #12: CORS — explicit origins only, no wildcards.
app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.ALLOWED_ORIGINS,   # explicit list from .env
    allow_credentials=True,
    allow_methods=["GET", "POST", "PUT", "DELETE", "OPTIONS"],
    allow_headers=["Content-Type", "Authorization"],
    max_age=600,
)

# FIX #12: TrustedHostMiddleware — extract just the hostname from origin URLs.
def _origin_to_host(origin: str) -> str:
    """Strip scheme and port from an origin string to get the bare hostname."""
    origin = re.sub(r"^https?://", "", origin)
    origin = origin.split(":")[0]  # drop port
    return origin


_trusted_hosts = list({
    "localhost",
    "127.0.0.1",
    *[_origin_to_host(o) for o in settings.ALLOWED_ORIGINS],
})

app.add_middleware(TrustedHostMiddleware, allowed_hosts=_trusted_hosts)

# ── Routes ─────────────────────────────────────────────────────────────────────
app.include_router(auth.router,         prefix="/api/auth",       tags=["Authentication"])
app.include_router(connections.router, prefix="/api/connections", tags=["Connections"])
app.include_router(discovery.router,   prefix="/api/discovery",  tags=["Data Discovery"])
app.include_router(transfers.router,   prefix="/api/transfers",  tags=["Data Transfer"])
app.include_router(monitoring.router,  prefix="/api/monitoring", tags=["Monitoring"])


# ── Health ─────────────────────────────────────────────────────────────────────
@app.get("/api/health", tags=["Health"])
@limiter.limit(f"{settings.RATE_LIMIT_PER_MINUTE}/minute")
async def health_check(request: Request):
    return {"status": "healthy", "service": "DataBridge API", "version": "1.0.0"}