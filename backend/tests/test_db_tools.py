"""
Tests for DB tool security guardrails and correctness.

Covers:
- _safe_table: injection guard
- _check_query_guardrails: SELECT-only, blocked keywords, table whitelist
- query_db: end-to-end guardrail enforcement + scope annotation
- describe_table: queryable vs internal table behaviour
- list_tables, list_tickers: shape checks
"""

import pytest

from app.tools.db_tool import (
    QUERYABLE_TABLES,
    _check_query_guardrails,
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
# _check_query_guardrails — unit tests (no DB required)
# ---------------------------------------------------------------------------


def test_guardrail_allows_simple_select():
    assert _check_query_guardrails("SELECT * FROM demo_prices") is None


def test_guardrail_allows_select_with_where():
    sql = "SELECT date, close FROM demo_prices WHERE ticker = 'MSFT'"
    assert _check_query_guardrails(sql) is None


def test_guardrail_allows_select_with_join():
    sql = (
        "SELECT d.date, d.close, c.display_name "
        "FROM demo_prices d JOIN dataset_catalog c ON d.ticker = c.table_name"
    )
    assert _check_query_guardrails(sql) is None


def test_guardrail_rejects_non_select():
    result = _check_query_guardrails("DELETE FROM demo_prices")
    assert result is not None
    assert "SELECT" in result


def test_guardrail_rejects_insert():
    result = _check_query_guardrails("INSERT INTO demo_prices VALUES (1,2,3)")
    assert result is not None


def test_guardrail_rejects_update():
    result = _check_query_guardrails("UPDATE demo_prices SET close=1")
    assert result is not None


def test_guardrail_rejects_drop_keyword_in_select():
    # DROP inside a SELECT (e.g. in a subquery comment trick)
    sql = "SELECT * FROM demo_prices; DROP TABLE demo_prices--"
    result = _check_query_guardrails(sql)
    assert result is not None
    assert "DROP" in result


def test_guardrail_rejects_truncate():
    result = _check_query_guardrails("TRUNCATE demo_prices")
    assert result is not None


def test_guardrail_rejects_pg_sleep():
    # Timing attack via subquery
    sql = "SELECT * FROM demo_prices WHERE (SELECT PG_SLEEP(5)) IS NOT NULL"
    result = _check_query_guardrails(sql)
    assert result is not None
    assert "PG_SLEEP" in result


def test_guardrail_rejects_information_schema():
    sql = "SELECT * FROM information_schema.tables"
    result = _check_query_guardrails(sql)
    assert result is not None
    assert "INFORMATION_SCHEMA" in result


def test_guardrail_rejects_copy():
    sql = "COPY demo_prices TO '/tmp/out.csv'"
    result = _check_query_guardrails(sql)
    assert result is not None


def test_guardrail_blocks_internal_table_agent_runs():
    sql = "SELECT * FROM agent_runs"
    result = _check_query_guardrails(sql)
    assert result is not None
    assert "agent_runs" in result


def test_guardrail_blocks_internal_table_approval_requests():
    sql = "SELECT * FROM approval_requests"
    result = _check_query_guardrails(sql)
    assert result is not None
    assert "approval_requests" in result


def test_guardrail_blocks_internal_table_prompt_versions():
    sql = "SELECT content FROM prompt_versions WHERE is_active = TRUE"
    result = _check_query_guardrails(sql)
    assert result is not None
    assert "prompt_versions" in result


def test_guardrail_blocks_internal_table_tasks():
    sql = "SELECT * FROM tasks"
    result = _check_query_guardrails(sql)
    assert result is not None


def test_guardrail_blocks_internal_table_tool_calls():
    sql = "SELECT * FROM tool_calls"
    result = _check_query_guardrails(sql)
    assert result is not None


def test_guardrail_blocks_mixed_allowed_and_blocked():
    # Subquery joining an internal table — should be blocked
    sql = (
        "SELECT d.* FROM demo_prices d "
        "JOIN agent_runs r ON d.ticker = r.id::text"
    )
    result = _check_query_guardrails(sql)
    assert result is not None
    assert "agent_runs" in result


def test_guardrail_error_message_includes_whitelist():
    sql = "SELECT * FROM tasks"
    result = _check_query_guardrails(sql)
    assert "demo_prices" in result  # whitelist hint in error


def test_queryable_tables_contains_expected_tables():
    assert "demo_prices" in QUERYABLE_TABLES
    assert "dataset_catalog" in QUERYABLE_TABLES
    assert "knowledge_documents" in QUERYABLE_TABLES
    # internal tables must NOT be in whitelist
    assert "agent_runs" not in QUERYABLE_TABLES
    assert "approval_requests" not in QUERYABLE_TABLES
    assert "prompt_versions" not in QUERYABLE_TABLES
    assert "tool_calls" not in QUERYABLE_TABLES


# ---------------------------------------------------------------------------
# query_db — end-to-end guardrail (returns error dict, no exception)
# ---------------------------------------------------------------------------


@pytest.mark.asyncio
async def test_query_db_rejects_delete():
    result = await query_db("DELETE FROM demo_prices")
    assert "error" in result
    assert result["scope"] == "blocked"
    assert result["policy"] == "query_db_guardrail_v1"


@pytest.mark.asyncio
async def test_query_db_rejects_drop():
    result = await query_db("DROP TABLE demo_prices")
    assert "error" in result
    assert result["scope"] == "blocked"


@pytest.mark.asyncio
async def test_query_db_rejects_insert():
    result = await query_db("INSERT INTO demo_prices VALUES (1)")
    assert "error" in result
    assert result["scope"] == "blocked"


@pytest.mark.asyncio
async def test_query_db_rejects_update():
    result = await query_db("UPDATE demo_prices SET close=1")
    assert "error" in result
    assert result["scope"] == "blocked"


@pytest.mark.asyncio
async def test_query_db_rejects_with_leading_whitespace():
    result = await query_db("   delete from demo_prices")
    assert "error" in result
    assert result["scope"] == "blocked"


@pytest.mark.asyncio
async def test_query_db_rejects_internal_table():
    result = await query_db("SELECT * FROM agent_runs LIMIT 5")
    assert "error" in result
    assert result["scope"] == "blocked"
    assert "agent_runs" in result["error"]


@pytest.mark.asyncio
async def test_query_db_rejects_prompt_versions():
    result = await query_db("SELECT content FROM prompt_versions")
    assert "error" in result
    assert result["scope"] == "blocked"


@pytest.mark.asyncio
async def test_query_db_rejects_pg_sleep():
    sql = "SELECT * FROM demo_prices WHERE (SELECT PG_SLEEP(5)) IS NOT NULL"
    result = await query_db(sql)
    assert "error" in result
    assert result["scope"] == "blocked"


@pytest.mark.asyncio
async def test_query_db_allowed_select_has_scope(monkeypatch, session_factory):
    monkeypatch.setattr("app.tools.db_tool.AsyncSessionLocal", session_factory)
    result = await query_db("SELECT * FROM demo_prices LIMIT 5")
    # May return empty rows in test DB but should not be blocked
    assert result.get("scope") != "blocked"
    assert result.get("policy") == "query_db_guardrail_v1"
    assert "scope" in result
    assert "demo_prices" in result["scope"]


# ---------------------------------------------------------------------------
# list_tables — mock execute to avoid Postgres-only SQL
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


# ---------------------------------------------------------------------------
# describe_table — queryable vs internal table behaviour
# ---------------------------------------------------------------------------


@pytest.mark.asyncio
async def test_describe_table_invalid_name_returns_error():
    result = await describe_table("bad-table-name!")
    assert "error" in result


@pytest.mark.asyncio
async def test_describe_table_queryable_has_sample(monkeypatch, session_factory):
    monkeypatch.setattr(
        "app.tools.db_tool.AsyncSessionLocal", session_factory
    )
    result = await describe_table("demo_prices")
    if "error" not in result:
        assert result.get("queryable") is True
        assert result.get("note") is None
        assert "sample" in result


@pytest.mark.asyncio
async def test_describe_table_internal_no_sample(monkeypatch, session_factory):
    monkeypatch.setattr(
        "app.tools.db_tool.AsyncSessionLocal", session_factory
    )
    result = await describe_table("agent_runs")
    if "error" not in result:
        assert result.get("queryable") is False
        assert result.get("sample") == []
        assert result.get("note") is not None
