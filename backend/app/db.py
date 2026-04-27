"""Async database engine, session factory, and dependency for Postgres on Railway."""

from __future__ import annotations

import os
import ssl
from collections.abc import AsyncGenerator

from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine
from sqlmodel import SQLModel

from .config import get_settings
from .utils.logging import get_logger

logger = get_logger(__name__)

settings = get_settings()


def _to_async_db_url(url: str) -> str:
    """Convert a sync-style Postgres URL into an asyncpg-compatible URL.

    Railway provides URLs like ``postgresql://user:pass@host:port/db`` (or the
    legacy ``postgres://`` scheme). Both must be rewritten to use the asyncpg
    driver before being passed to SQLAlchemy's async engine.
    """

    if url.startswith("postgresql+asyncpg://"):
        return url
    if url.startswith("postgresql://"):
        return url.replace("postgresql://", "postgresql+asyncpg://", 1)
    if url.startswith("postgres://"):
        return url.replace("postgres://", "postgresql+asyncpg://", 1)
    return url


ASYNC_DATABASE_URL = _to_async_db_url(settings.DATABASE_URL)


def _build_ssl_context() -> ssl.SSLContext:
    """SSL context for managed Postgres (Railway / Render / Supabase).

    These providers terminate TLS at a proxy that often uses a
    self-signed cert chain. The conventional choice — equivalent to the
    libpq ``sslmode=require`` semantics — is to encrypt the connection
    but skip cert verification. Override by providing ``DATABASE_SSL=verify``
    in the environment if your provider gives you a valid CA chain.
    """

    mode = os.getenv("DATABASE_SSL", "require").lower()
    ctx = ssl.create_default_context()
    if mode == "verify":
        return ctx
    ctx.check_hostname = False
    ctx.verify_mode = ssl.CERT_NONE
    return ctx


_ssl_context = _build_ssl_context()

engine = create_async_engine(
    ASYNC_DATABASE_URL,
    echo=False,
    pool_pre_ping=True,
    pool_size=5,
    max_overflow=10,
    connect_args={"ssl": _ssl_context},
)

async_session_maker = async_sessionmaker(
    engine,
    class_=AsyncSession,
    expire_on_commit=False,
)


async def init_db() -> None:
    """Create all tables on startup. Suitable for the prototype only."""

    # Import models so SQLModel metadata is populated before create_all.
    from . import models  # noqa: F401

    async with engine.begin() as conn:
        await conn.run_sync(SQLModel.metadata.create_all)
    logger.info("Database initialized at %s", _redact(ASYNC_DATABASE_URL))


async def get_session() -> AsyncGenerator[AsyncSession, None]:
    """FastAPI dependency that yields a managed AsyncSession."""

    async with async_session_maker() as session:
        yield session


def _redact(url: str) -> str:
    """Hide credentials in log output."""

    if "@" not in url:
        return url
    head, tail = url.split("@", 1)
    if "//" in head:
        scheme, _ = head.split("//", 1)
        return f"{scheme}//***:***@{tail}"
    return f"***@{tail}"
