from pydantic import ValidationError
import pytest

from app.core.database import _prepare_database_url
from app.schemas.interview import (
    Difficulty,
    InterviewCreate,
    InterviewTurnEvaluationCreate,
)


def test_security_headers_are_present(client):
    response = client.get("/")

    assert response.status_code == 200
    assert response.headers["x-content-type-options"] == "nosniff"
    assert response.headers["x-frame-options"] == "DENY"
    assert response.headers["referrer-policy"] == "no-referrer"
    assert response.headers["content-security-policy"] == (
        "default-src 'none'; frame-ancestors 'none'; base-uri 'none'; form-action 'none'"
    )


def test_login_rate_limit_returns_429_after_limit(client):
    for _ in range(15):
        response = client.post(
            "/api/v1/auth/login",
            json={"email": "security-test@example.com", "password": "bad-password"},
        )
        assert response.status_code == 401

    limited_response = client.post(
        "/api/v1/auth/login",
        json={"email": "security-test@example.com", "password": "bad-password"},
    )

    assert limited_response.status_code == 429


def test_interview_role_is_trimmed_and_bounded():
    interview = InterviewCreate(
        role="  Backend Developer  ",
        difficulty=Difficulty.INTERMEDIATE,
    )

    assert interview.role == "Backend Developer"

    for invalid_role in ("   ", "R" * 121):
        try:
            InterviewCreate(
                role=invalid_role,
                difficulty=Difficulty.INTERMEDIATE,
            )
        except ValidationError:
            pass
        else:
            raise AssertionError("Invalid role should fail schema validation")


def test_evaluation_feedback_is_trimmed_and_bounded():
    evaluation = InterviewTurnEvaluationCreate(score=8, feedback="  Clear answer.  ")

    assert evaluation.feedback == "Clear answer."

    try:
        InterviewTurnEvaluationCreate(score=8, feedback=" " * 5_001)
    except ValidationError:
        pass
    else:
        raise AssertionError("Overlong feedback should fail schema validation")


def test_production_database_url_requires_tls():
    database_url = _prepare_database_url(
        "postgres://user:password@db.example/aura",
        production=True,
    )

    assert database_url.drivername == "postgresql+psycopg"
    assert database_url.query["sslmode"] == "require"


def test_production_database_url_preserves_stronger_tls_mode():
    database_url = _prepare_database_url(
        "postgresql+psycopg://user:password@db.example/aura?sslmode=verify-full",
        production=True,
    )

    assert database_url.query["sslmode"] == "verify-full"


@pytest.mark.parametrize(
    "source_url",
    [
        "postgres://user:password@db.example/aura",
        "postgresql://user:password@db.example/aura",
        "postgresql+psycopg2://user:password@db.example/aura",
    ],
)
def test_production_database_url_uses_installed_psycopg_driver(source_url):
    database_url = _prepare_database_url(source_url, production=True)

    assert database_url.drivername == "postgresql+psycopg"


def test_production_database_url_rejects_non_postgresql_database():
    with pytest.raises(RuntimeError, match="must use PostgreSQL"):
        _prepare_database_url("sqlite:///aura.db", production=True)
