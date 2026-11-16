import pytest

from app.core.rate_limit import _is_secure_production_storage_uri


@pytest.mark.parametrize(
    "storage_uri",
    [
        "rediss://default:secret@redis.example.com:6379/0",
        "redis://red-dbg123abc:6379",
        "redis://default:secret@red-dbg123abc:6379/0",
    ],
)
def test_production_accepts_tls_or_render_internal_redis(storage_uri):
    assert _is_secure_production_storage_uri(storage_uri) is True


@pytest.mark.parametrize(
    "storage_uri",
    [
        "memory://",
        "redis://localhost:6379/0",
        "redis://redis.example.com:6379/0",
        "redis://red-dbg123abc.render.com:6379/0",
        "redis://red-dbg123abc:6380/0",
        "redis://red-dbg123abc:not-a-port/0",
        "not-a-url",
    ],
)
def test_production_rejects_plaintext_non_render_or_malformed_redis(storage_uri):
    assert _is_secure_production_storage_uri(storage_uri) is False
