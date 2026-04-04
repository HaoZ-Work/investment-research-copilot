import pytest
import pytest_asyncio
from fastapi import FastAPI
from httpx import AsyncClient, ASGITransport
from sqlalchemy import JSON, event
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.ext.asyncio import create_async_engine, async_sessionmaker
from sqlmodel import SQLModel

from app.api.routes import approvals, data, prompts, providers, runs, tasks
from app.db.database import get_session


def _replace_jsonb_with_json(target, connection, **kw):
    """Replace PostgreSQL JSONB columns with plain JSON for SQLite."""
    for table in SQLModel.metadata.tables.values():
        for col in table.columns:
            if isinstance(col.type, JSONB):
                col.type = JSON()


@pytest_asyncio.fixture
async def session_factory(tmp_path):
    engine = create_async_engine(
        f"sqlite+aiosqlite:///{tmp_path / 'test.db'}",
        connect_args={"check_same_thread": False},
    )

    # Patch JSONB → JSON before SQLite DDL is generated
    event.listen(SQLModel.metadata, "before_create", _replace_jsonb_with_json)
    try:
        async with engine.begin() as conn:
            await conn.run_sync(SQLModel.metadata.create_all)
    finally:
        event.remove(SQLModel.metadata, "before_create", _replace_jsonb_with_json)

    factory = async_sessionmaker(engine, expire_on_commit=False)
    yield factory
    await engine.dispose()


@pytest_asyncio.fixture
async def session(session_factory):
    async with session_factory() as s:
        yield s


@pytest_asyncio.fixture
async def client(session_factory):
    test_app = FastAPI(title="Investment Research Copilot API Test")
    test_app.include_router(tasks.router, prefix="/tasks", tags=["tasks"])
    test_app.include_router(runs.router, prefix="/runs", tags=["runs"])
    test_app.include_router(approvals.router, prefix="/approvals", tags=["approvals"])
    test_app.include_router(prompts.router, prefix="/prompts", tags=["prompts"])
    test_app.include_router(data.router, prefix="/data", tags=["data"])
    test_app.include_router(providers.router, prefix="/providers", tags=["providers"])

    async def override_get_session():
        async with session_factory() as s:
            yield s

    test_app.dependency_overrides[get_session] = override_get_session

    async with AsyncClient(
        transport=ASGITransport(app=test_app),
        base_url="http://test",
    ) as c:
        yield c
    test_app.dependency_overrides.clear()
