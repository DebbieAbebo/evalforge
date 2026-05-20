"""
Shared pytest fixtures.

Architecture notes:
- Each test gets a fresh transaction that is rolled back after completion.
  This is faster and safer than truncating tables between tests.
- The test engine uses NullPool to avoid connection sharing across tests.
- Settings are overridden via env vars so tests never touch production DB.
"""

import asyncio
import os
from collections.abc import AsyncGenerator
from typing import Any

import pytest
import pytest_asyncio
from fastapi import FastAPI
from httpx import ASGITransport, AsyncClient
from sqlalchemy.ext.asyncio import AsyncEngine, AsyncSession, async_sessionmaker, create_async_engine
from sqlalchemy.pool import NullPool

# Must be set before importing app modules
os.environ.setdefault("DB_HOST", "localhost")
os.environ.setdefault("DB_PORT", "5432")
os.environ.setdefault("DB_USER", "evalforge")
os.environ.setdefault("DB_PASSWORD", "evalforge")
os.environ.setdefault("DB_NAME", "evalforge_test")
os.environ.setdefault("ENVIRONMENT", "test")

from app.core.settings import get_settings  # noqa: E402
from app.db.base import Base  # noqa: E402
from app.db.session import get_db_session  # noqa: E402
from app.main import create_app  # noqa: E402


@pytest.fixture(scope="session")
def event_loop_policy() -> asyncio.DefaultEventLoopPolicy:
    return asyncio.DefaultEventLoopPolicy()


@pytest_asyncio.fixture(scope="session")
async def test_engine() -> AsyncGenerator[AsyncEngine, None]:
    settings = get_settings()
    engine = create_async_engine(settings.database_url, poolclass=NullPool, echo=False)
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)
    yield engine
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.drop_all)
    await engine.dispose()


@pytest_asyncio.fixture
async def db_session(test_engine: AsyncEngine) -> AsyncGenerator[AsyncSession, None]:
    """
    Per-test session with automatic rollback.
    Tests run inside a savepoint so the outer transaction is never committed.
    """
    async with test_engine.connect() as conn:
        await conn.begin()
        session_factory = async_sessionmaker(
            bind=conn, class_=AsyncSession, expire_on_commit=False, autoflush=False
        )
        async with session_factory() as session:
            yield session
            await session.rollback()


@pytest_asyncio.fixture
async def client(db_session: AsyncSession) -> AsyncGenerator[AsyncClient, None]:
    app = create_app()
    app.dependency_overrides[get_db_session] = lambda: db_session

    async with AsyncClient(
        transport=ASGITransport(app=app),
        base_url="http://test",
    ) as ac:
        yield ac


# ---- Shared factory helpers ----

def make_dataset_payload(
    name: str = "Test Dataset",
    rows: list[dict] | None = None,
) -> dict[str, Any]:
    if rows is None:
        rows = [
            {"input": "What is 2+2?", "expected_output": "4"},
            {"input": "Capital of France?", "expected_output": "Paris"},
        ]
    return {"name": name, "rows": rows}
