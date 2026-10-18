import os
import re
from pathlib import Path

import pytest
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
from app.main import app
from app.models.coding_submission import CodingSubmission
from app.models.interview import Interview
from app.models.interview_turn import InterviewTurn
from app.models.user import User


@pytest.fixture(autouse=True)
def reset_test_database():
    Base.metadata.drop_all(bind=engine)
    Base.metadata.create_all(bind=engine)

    yield

    Base.metadata.drop_all(bind=engine)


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