import os
import re
from urllib.parse import urlparse

from fastapi import Request
from slowapi import Limiter
from slowapi.util import get_remote_address

from app.core.security import decode_access_token


def _is_secure_production_storage_uri(storage_uri: str) -> bool:
    """Allow TLS Redis URLs and Render's private, non-TLS Key Value URL."""
    try:
        parsed = urlparse(storage_uri)
        hostname = parsed.hostname or ""
        port = parsed.port
    except ValueError:
        return False

    if parsed.scheme == "rediss":
        return bool(hostname)

    # Render's internal Key Value URL uses redis://red-<service-id>:6379
    # over its private network. Do not allow arbitrary plaintext Redis hosts.
    return (
        parsed.scheme == "redis"
        and port == 6379
        and re.fullmatch(r"red-[a-zA-Z0-9-]+", hostname) is not None
    )


def _rate_limit_key(request: Request) -> str:
    """Limit authenticated callers by account and public callers by client IP."""
    authorization = request.headers.get("authorization", "")
    scheme, _, token = authorization.partition(" ")

    if scheme.lower() == "bearer" and token:
        try:
            return f"user:{decode_access_token(token)}"
        except ValueError:
            pass

    return f"ip:{get_remote_address(request)}"


rate_limit_storage_uri = os.getenv("RATE_LIMIT_STORAGE_URI", "memory://").strip()
if not rate_limit_storage_uri:
    rate_limit_storage_uri = "memory://"

is_production = (
    os.getenv("AURA_ENVIRONMENT", "").strip().lower() == "production"
    or os.getenv("VERCEL") == "1"
    or os.getenv("RENDER", "").strip().lower() == "true"
)
if is_production and not _is_secure_production_storage_uri(rate_limit_storage_uri):
    raise RuntimeError(
        "Production requires RATE_LIMIT_STORAGE_URI to use a TLS Redis URL "
        "(rediss://) or a Render internal Key Value URL "
        "(redis://red-<service-id>:6379)"
    )

limiter = Limiter(
    key_func=_rate_limit_key,
    default_limits=["120/minute"],
    storage_uri=rate_limit_storage_uri,
    strategy="fixed-window",
    # FastAPI endpoint return values are often serialized after the endpoint
    # function returns, so SlowAPI cannot safely inject headers into them.
    # The 429 exception handler still enforces the limits without response headers.
    headers_enabled=False,
)
