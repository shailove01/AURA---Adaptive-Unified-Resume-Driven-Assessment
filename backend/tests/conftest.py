import os
import re
from pathlib import Path

import pytest
from sqlalchemy import text
from dotenv import load_dotenv
from fastapi.testclient import TestClient


backend_dir = Path(__file__).resolve().parents[1]
load_dotenv(backend_dir.parent / ".env")

configured_test_database_url = os.getenv("TEST_DATABASE_URL")

if configured_test_database_url:
    test_database_url = configured_test_database_url
else:
    source_database_url = os.getenv("DATABASE_URL")

    if not source_database_url:
        raise RuntimeError(
            "DATABASE_URL or TEST_DATABASE_URL is not configured"
        )

    test_database_url = re.sub(
        r"/[^/?]+(\?.*)?$",
        r"/aura_test\1",
        source_database_url,
    )

if not test_database_url.split("?", 1)[0].endswith("/aura_test"):
    raise RuntimeError("Tests must use the aura_test database")

os.environ["DATABASE_URL"] = test_database_url


from app.core.database import Base, SessionLocal, engine
from app.core.database import get_db
from app.core.rate_limit import limiter
from app.main import app
from app.models.coding_submission import CodingSubmission
from app.models.company_pattern import CompanyPattern, CompanyPatternVersion
from app.models.college import College
from app.models.interview import Interview
from app.models.interview_turn import InterviewTurn
from app.models.user import User


@pytest.fixture(autouse=True)
def reset_test_database():
    limiter.reset()

    # The users/college_sections relationship is cyclic, so metadata.drop_all()
    # cannot order those unnamed foreign keys on PostgreSQL. Drop only tables
    # declared by the test metadata; conftest has already enforced aura_test.
    with engine.begin() as connection:
        for table in reversed(tuple(Base.metadata.tables.values())):
            connection.execute(
                text(f'DROP TABLE IF EXISTS "{table.name}" CASCADE')
            )

    Base.metadata.create_all(bind=engine)

    # Most API tests register against the built-in legacy workspace. Mark that
    # fixture workspace as legacy so those tests don't bypass real license
    # checks or depend on a production activation key.
    with SessionLocal() as seed_session:
        legacy_college = (
            seed_session.query(College)
            .filter(College.slug == "aura-workspace")
            .first()
        )
        if legacy_college is None:
            legacy_college = College(
                name="AURA Workspace",
                slug="aura-workspace",
                is_legacy=True,
            )
            seed_session.add(legacy_college)
        else:
            legacy_college.is_legacy = True
        seed_session.commit()

    yield

    limiter.reset()
    with engine.begin() as connection:
        for table in reversed(tuple(Base.metadata.tables.values())):
            connection.execute(
                text(f'DROP TABLE IF EXISTS "{table.name}" CASCADE')
            )


@pytest.fixture
def db_session():
    session = SessionLocal()

    try:
        yield session
    finally:
        session.close()


@pytest.fixture
def client(db_session):
    def override_get_db():
        yield db_session

    app.dependency_overrides[get_db] = override_get_db

    with TestClient(app) as test_client:
        yield test_client

    app.dependency_overrides.clear()
