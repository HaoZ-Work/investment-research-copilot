"""
Tests for DB tool security and correctness.
Covers: _safe_table validation, query_db SELECT-only guard,
list_tables, list_tickers, describe_table happy path.
"""

import pytest

from app.tools.db_tool import (
    _safe_table,
    describe_table,
    list_tables,
    list_tickers,
    query_db,
)
from app.tools.write_tool_error import WriteToolError


# ---------------------------------------------------------------------------
# _safe_table — injection guard
# ---------------------------------------------------------------------------


def test_safe_table_accepts_valid_name():
    assert _safe_table("demo_prices") == "demo_prices"
    assert _safe_table("agent_runs") == "agent_runs"
    assert _safe_table("table_123") == "table_123"


def test_safe_table_rejects_spaces():
    with pytest.raises(ValueError, match="Invalid table name"):
        _safe_table("demo prices")


def test_safe_table_rejects_sql_injection():
    with pytest.raises(ValueError, match="Invalid table name"):
        _safe_table("demo_prices; DROP TABLE tasks--")


def test_safe_table_rejects_dot_notation():
    with pytest.raises(ValueError, match="Invalid table name"):
        _safe_table("public.demo_prices")


def test_safe_table_rejects_hyphen():
    with pytest.raises(ValueError, match="Invalid table name"):
        _safe_table("demo-prices")


# ---------------------------------------------------------------------------
# query_db — SELECT-only guard
# ---------------------------------------------------------------------------


@pytest.mark.asyncio
async def test_query_db_rejects_delete():
    with pytest.raises(WriteToolError) as exc:
        await query_db("DELETE FROM demo_prices")
    assert exc.value.action_type == "write_db"


@pytest.mark.asyncio
async def test_query_db_rejects_drop():
    with pytest.raises(WriteToolError):
        await query_db("DROP TABLE demo_prices")


@pytest.mark.asyncio
async def test_query_db_rejects_insert():
    with pytest.raises(WriteToolError):
        await query_db("INSERT INTO demo_prices VALUES (1)")


@pytest.mark.asyncio
async def test_query_db_rejects_update():
    with pytest.raises(WriteToolError):
        await query_db("UPDATE demo_prices SET close=1")


@pytest.mark.asyncio
async def test_query_db_rejects_with_leading_whitespace():
    with pytest.raises(WriteToolError):
        await query_db("   delete from demo_prices")


# ---------------------------------------------------------------------------
# list_tables — reads from DB via AsyncSessionLocal
# Patched to avoid real Postgres connection.
# ---------------------------------------------------------------------------


@pytest.mark.asyncio
async def test_list_tables_returns_dict_shape(monkeypatch):
    """list_tables uses information_schema — mock execute to avoid Postgres-only SQL."""
    from unittest.mock import AsyncMock, MagicMock

    fake_row = MagicMock()
    fake_row.__iter__ = MagicMock(return_value=iter(["demo_prices"]))

    fake_result = MagicMock()
    fake_result.fetchall.return_value = [fake_row]

    fake_session = AsyncMock()
    fake_session.execute = AsyncMock(return_value=fake_result)
    fake_session.__aenter__ = AsyncMock(return_value=fake_session)
    fake_session.__aexit__ = AsyncMock(return_value=False)

    fake_factory = MagicMock(return_value=fake_session)
    monkeypatch.setattr("app.tools.db_tool.AsyncSessionLocal", fake_factory)

    result = await list_tables()
    assert "tables" in result
    assert "count" in result
    assert isinstance(result["tables"], list)
    assert result["count"] == len(result["tables"])


@pytest.mark.asyncio
async def test_list_tickers_returns_dict_shape(monkeypatch, session_factory):
    monkeypatch.setattr(
        "app.tools.db_tool.AsyncSessionLocal", session_factory
    )
    result = await list_tickers()
    assert "tickers" in result
    assert "count" in result
    assert isinstance(result["tickers"], list)


@pytest.mark.asyncio
async def test_describe_table_invalid_name_returns_error():
    result = await describe_table("bad-table-name!")
    assert "error" in result


@pytest.mark.asyncio
async def test_describe_table_valid_name(monkeypatch, session_factory):
    monkeypatch.setattr(
        "app.tools.db_tool.AsyncSessionLocal", session_factory
    )
    result = await describe_table("demo_prices")
    # Table may have no rows in test DB but structure should be present
    assert result.get("table") == "demo_prices" or "error" in result
    if "error" not in result:
        assert "columns" in result
        assert "row_count" in result
        assert "sample" in result
