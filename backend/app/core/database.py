import os
from dotenv import load_dotenv
from sqlalchemy import create_engine
from sqlalchemy.engine import make_url
from sqlalchemy.orm import DeclarativeBase, sessionmaker

load_dotenv()

raw_database_url = os.getenv("DATABASE_URL")

if not raw_database_url:
    raise RuntimeError("DATABASE_URL is not configured")

is_production = (
    os.getenv("AURA_ENVIRONMENT", "").strip().lower() == "production"
    or os.getenv("VERCEL") == "1"
    or os.getenv("RENDER", "").strip().lower() == "true"
)


def _prepare_database_url(database_url: str, *, production: bool):
    # Render and other hosts may provide PostgreSQL URLs without the
    # SQLAlchemy psycopg driver suffix.
    if database_url.startswith("postgres://"):
        database_url = "postgresql://" + database_url.removeprefix("postgres://")

    if database_url.startswith("postgresql+psycopg2://"):
        database_url = "postgresql+psycopg://" + database_url.removeprefix(
            "postgresql+psycopg2://"
        )

    if database_url.startswith("postgresql://"):
        database_url = "postgresql+psycopg://" + database_url.removeprefix(
            "postgresql://"
        )

    if not production:
        return database_url

    database_url = make_url(database_url)
    if not database_url.drivername.startswith("postgresql"):
        raise RuntimeError("Production DATABASE_URL must use PostgreSQL")

    sslmode = database_url.query.get("sslmode", "").lower()
    if sslmode not in {"require", "verify-ca", "verify-full"}:
        database_url = database_url.update_query_dict(
            {"sslmode": "require"}
        )
    return database_url


DATABASE_URL = _prepare_database_url(raw_database_url, production=is_production)

engine_options = {"pool_pre_ping": True}

# Vercel can create many short-lived function instances. Keep each instance's
# local pool small and rely on the hosted database's pooled connection URL.
if os.getenv("VERCEL") == "1":
    engine_options.update(
        pool_size=1,
        max_overflow=0,
        pool_recycle=300,
    )

engine = create_engine(DATABASE_URL, **engine_options)
SessionLocal = sessionmaker(
    bind=engine,
    autoflush=False,
    autocommit=False)


class Base(DeclarativeBase):
    pass
def get_db():
    db = SessionLocal()

    try:
        yield db
    finally:
        db.close()
