
import asyncio
import logging
import os
from contextlib import asynccontextmanager
from datetime import datetime, timedelta, timezone
from dotenv import load_dotenv

load_dotenv()

is_production = (
    os.getenv("AURA_ENVIRONMENT", "").strip().lower() == "production"
    or os.getenv("VERCEL") == "1"
    or os.getenv("RENDER", "").strip().lower() == "true"
)


def _scrub_sentry_event(event, hint):
    """Keep request payloads, credentials, and user identity out of telemetry."""
    request_data = event.get("request")
    if isinstance(request_data, dict):
        for key in ("data", "cookies", "query_string"):
            request_data.pop(key, None)
        headers = request_data.get("headers")
        if isinstance(headers, dict):
            for name in list(headers):
                if name.lower() in {"authorization", "cookie", "set-cookie"}:
                    headers.pop(name, None)
    event.pop("user", None)
    return event


sentry_dsn = os.getenv("SENTRY_DSN", "").strip()
if sentry_dsn:
    import sentry_sdk

    sentry_sdk.init(
        dsn=sentry_dsn,
        environment=os.getenv(
            "SENTRY_ENVIRONMENT", "production" if is_production else "development"
        ),
        send_default_pii=False,
        traces_sample_rate=0.0,
        before_send=_scrub_sentry_event,
    )

from fastapi.middleware.cors import CORSMiddleware
from fastapi import Depends, FastAPI, HTTPException, Request, status
from slowapi.errors import RateLimitExceeded
from starlette.responses import JSONResponse
from app.api.interview import router as interview_router
from app.api.auth import  router as auth_router
from app.api.admin import router as admin_router, faculty_router
from app.api.resume import router as resume_router
from app.api.resume_insights import router as resume_insights_router
from app.api.owner import router as owner_router
from app.api.company_patterns import refresh_pattern_source, router as company_patterns_router
from app.models.company_pattern import CompanyPattern
from sqlalchemy import text
from sqlalchemy.orm import Session
from app.core.database import SessionLocal, get_db
from app.core.rate_limit import limiter

def _get_allowed_origins() -> list[str]:
    default_origins = (
        "http://tauri.localhost,http://localhost:5173"
        if is_production
        else "http://localhost:3000,http://localhost:5173,http://tauri.localhost"
    )
    configured_origins = os.getenv(
        "CORS_ORIGINS",
        default_origins,
    )
    return [
        origin.strip()
        for origin in configured_origins.split(",")
        if origin.strip()
    ]


allowed_origins = _get_allowed_origins()


def _check_due_company_pattern_sources() -> None:
    cutoff = datetime.now(timezone.utc) - timedelta(hours=24)
    with SessionLocal() as db:
        patterns = (
            db.query(CompanyPattern)
            .filter((CompanyPattern.checked_at.is_(None)) | (CompanyPattern.checked_at <= cutoff))
            .with_for_update(skip_locked=True)
            .all()
        )
        for pattern in patterns:
            try:
                refresh_pattern_source(pattern)
            except Exception:
                logging.getLogger(__name__).exception(
                    "Could not check company source for pattern %s", pattern.id
                )
        db.commit()


@asynccontextmanager
async def app_lifespan(_app):
    task = None
    if is_production:
        async def monitor_sources():
            while True:
                try:
                    await asyncio.to_thread(_check_due_company_pattern_sources)
                except Exception:
                    logging.getLogger(__name__).exception(
                        "Scheduled company source check failed"
                    )
                await asyncio.sleep(24 * 60 * 60)

        task = asyncio.create_task(monitor_sources())
    try:
        yield
    finally:
        if task is not None:
            task.cancel()
            try:
                await task
            except asyncio.CancelledError:
                pass

app = FastAPI(
    title = "AURA API",
    description = "Developed By Shailove Singh",
    version = "1.0.0",
    docs_url=None if is_production else "/docs",
    redoc_url=None if is_production else "/redoc",
    openapi_url=None if is_production else "/openapi.json",
    lifespan=app_lifespan,
)
app.state.limiter = limiter


async def rate_limit_exceeded_handler(
    request: Request, exc: RateLimitExceeded
) -> JSONResponse:
    return JSONResponse(
        status_code=429,
        content={
            "detail": "This action reached its request limit. Please try again later."
        },
    )


app.add_exception_handler(RateLimitExceeded, rate_limit_exceeded_handler)
app.include_router(interview_router, prefix="/api/v1")
app.include_router(auth_router, prefix="/api/v1")
app.include_router(admin_router, prefix="/api/v1")
app.include_router(faculty_router, prefix="/api/v1")
app.include_router(resume_router, prefix="/api/v1")
app.include_router(resume_insights_router, prefix="/api/v1")
app.include_router(owner_router, prefix="/api/v1")
app.include_router(company_patterns_router, prefix="/api/v1")
app.add_middleware(CORSMiddleware,
                   allow_origins=allowed_origins,
                   allow_credentials=False,
                   allow_methods=["GET","POST","PATCH","DELETE","OPTIONS"],
                   allow_headers=["Authorization","Content-Type"])


@app.middleware("http")
async def add_security_headers(request: Request, call_next):
    response = await call_next(request)
    response.headers.setdefault("X-Content-Type-Options", "nosniff")
    response.headers.setdefault("X-Frame-Options", "DENY")
    response.headers.setdefault("Referrer-Policy", "no-referrer")
    response.headers.setdefault(
        "Permissions-Policy",
        "camera=(self), microphone=(self), geolocation=()",
    )
    response.headers.setdefault("X-Permitted-Cross-Domain-Policies", "none")

    if request.url.scheme == "https":
        response.headers.setdefault(
            "Strict-Transport-Security",
            "max-age=31536000; includeSubDomains",
        )

    if request.url.path in {"/docs", "/redoc"}:
        response.headers.setdefault(
            "Content-Security-Policy",
            "default-src 'self'; script-src 'self' 'unsafe-inline' https://cdn.jsdelivr.net; "
            "style-src 'self' 'unsafe-inline' https://cdn.jsdelivr.net; "
            "img-src 'self' data: https://fastapi.tiangolo.com; "
            "connect-src 'self'; object-src 'none'; base-uri 'self'; frame-ancestors 'none'",
        )
    else:
        response.headers.setdefault(
            "Content-Security-Policy",
            "default-src 'none'; frame-ancestors 'none'; base-uri 'none'; form-action 'none'",
        )

    if request.url.path.startswith("/api/"):
        response.headers.setdefault("Cache-Control", "no-store")

    return response


@app.get("/")
async def root():
    return{
        "message": "Welcome to AURA API",
        "status" : "running"
    }

@app.get("/health")
def health_check(db: Session = Depends(get_db)):
    try:
        db.execute(text("SELECT 1"))
    except Exception:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Database is unavailable")

    return {
        "status": "healthy",
        "service": "aura-backend",
        "database": "connected"
    }
