#!/bin/sh
set -eu

database_url="${DATABASE_URL:?DATABASE_URL is required}"

case "$database_url" in
    postgres://*)
        database_url="postgresql+psycopg://${database_url#postgres://}"
        ;;
    postgresql://*)
        database_url="postgresql+psycopg://${database_url#postgresql://}"
        ;;
    postgresql+psycopg2://*)
        database_url="postgresql+psycopg://${database_url#postgresql+psycopg2://}"
        ;;
esac

export DATABASE_URL="$database_url"

alembic upgrade head
exec uvicorn app.main:app --host 0.0.0.0 --port "${PORT:-8000}"
