from fastapi import HTTPException, Request
from sqlalchemy import text
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine
from sqlalchemy.orm import DeclarativeBase

from app.core.config import settings


class Base(DeclarativeBase):
    pass


engine = create_async_engine(settings.postgres_uri, echo=False, future=True)
async_session_factory = async_sessionmaker(engine, expire_on_commit=False, class_=AsyncSession)


async def get_pg_db(request: Request):
    if not getattr(request.app.state, "postgres_available", True):
        raise HTTPException(
            status_code=503,
            detail="PostgreSQL is unavailable. Start PostgreSQL and restart the backend to use fund overlap features.",
        )
    try:
        async with async_session_factory() as session:
            yield session
    except (OSError, SQLAlchemyError) as exc:
        raise HTTPException(
            status_code=503,
            detail="PostgreSQL is unavailable. Start PostgreSQL and restart the backend to use fund overlap features.",
        ) from exc


async def init_postgres_models():
    # Fund/Holding tables must be imported before create_all runs so they
    # register on Base.metadata.
    from app.models import fund  # noqa: F401

    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)
        # No migration tool in this project yet; keep pre-existing dev
        # databases in sync with small, additive model changes.
        await conn.execute(text("ALTER TABLE holdings ADD COLUMN IF NOT EXISTS isin VARCHAR(20)"))


async def close_postgres_connection():
    await engine.dispose()
