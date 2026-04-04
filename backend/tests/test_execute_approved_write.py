"""
Unit tests for _execute_approved_write — the function that runs real SQL
after a write_db approval is granted.

All 4 operations are tested: insert, update, delete, backfill.
Uses the in-memory SQLite session_factory from conftest.
"""

from datetime import date

import pytest
from sqlalchemy import text

from app.api.routes.approvals import _execute_approved_write


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------

async def _count(session, ticker: str) -> int:
    result = await session.execute(
        text("SELECT COUNT(*) FROM demo_prices WHERE ticker = :t"),
        {"t": ticker},
    )
    return result.scalar()


async def _seed_row(session, ticker: str, d: str, close: float) -> None:
    await session.execute(
        text(
            "INSERT INTO demo_prices (date, ticker, close, returns, pnl) "
            "VALUES (:date, :ticker, :close, 0.0, 0.0)"
        ),
        {"date": date.fromisoformat(d), "ticker": ticker, "close": close},
    )
    await session.commit()


# ---------------------------------------------------------------------------
# INSERT
# ---------------------------------------------------------------------------


@pytest.mark.asyncio
async def test_execute_insert_writes_row(session):
    payload = {
        "operation": "insert",
        "table": "demo_prices",
        "ticker": "AAPL",
        "date": "2026-01-02",
        "close": 230.0,
        "returns": 0.01,
        "pnl": 10.0,
    }
    await _execute_approved_write(payload, session)
    await session.commit()
    assert await _count(session, "AAPL") == 1


@pytest.mark.asyncio
async def test_execute_insert_idempotent_on_conflict(session):
    payload = {
        "operation": "insert",
        "ticker": "MSFT",
        "date": "2026-01-02",
        "close": 400.0,
    }
    await _execute_approved_write(payload, session)
    await session.commit()
    # Insert same row again — ON CONFLICT DO NOTHING
    await _execute_approved_write(payload, session)
    await session.commit()
    assert await _count(session, "MSFT") == 1


# ---------------------------------------------------------------------------
# UPDATE
# ---------------------------------------------------------------------------


@pytest.mark.asyncio
async def test_execute_update_modifies_existing_row(session):
    await _seed_row(session, "NVDA", "2026-01-02", 500.0)
    payload = {
        "operation": "update",
        "ticker": "NVDA",
        "date": "2026-01-02",
        "updates": {"close": 550.0},
    }
    await _execute_approved_write(payload, session)
    await session.commit()
    result = await session.execute(
        text("SELECT close FROM demo_prices WHERE ticker='NVDA'")
    )
    assert result.scalar() == 550.0


@pytest.mark.asyncio
async def test_execute_update_multiple_fields(session):
    await _seed_row(session, "TSLA", "2026-01-02", 200.0)
    payload = {
        "operation": "update",
        "ticker": "TSLA",
        "date": "2026-01-02",
        "updates": {"close": 195.0, "returns": -0.025, "pnl": -50.0},
    }
    await _execute_approved_write(payload, session)
    await session.commit()
    row = (await session.execute(
        text("SELECT close, returns, pnl FROM demo_prices WHERE ticker='TSLA'")
    )).fetchone()
    assert row[0] == 195.0
    assert abs(row[1] - (-0.025)) < 1e-9
    assert row[2] == -50.0


@pytest.mark.asyncio
async def test_execute_update_noop_when_no_updates(session):
    # Should return early without error
    payload = {
        "operation": "update",
        "ticker": "GOOGL",
        "date": "2026-01-02",
        "updates": {},
    }
    result = await _execute_approved_write(payload, session)
    assert result is None


# ---------------------------------------------------------------------------
# DELETE
# ---------------------------------------------------------------------------


@pytest.mark.asyncio
async def test_execute_delete_all_for_ticker(session):
    await _seed_row(session, "MSFT", "2025-01-01", 300.0)
    await _seed_row(session, "MSFT", "2025-06-01", 310.0)
    await _seed_row(session, "AAPL", "2025-01-01", 180.0)
    payload = {
        "operation": "delete",
        "ticker": "MSFT",
    }
    await _execute_approved_write(payload, session)
    await session.commit()
    assert await _count(session, "MSFT") == 0
    # AAPL rows untouched
    assert await _count(session, "AAPL") == 1


@pytest.mark.asyncio
async def test_execute_delete_before_date(session):
    await _seed_row(session, "TSLA", "2025-01-01", 100.0)
    await _seed_row(session, "TSLA", "2025-06-01", 110.0)
    await _seed_row(session, "TSLA", "2026-01-01", 120.0)
    payload = {
        "operation": "delete",
        "ticker": "TSLA",
        "before_date": "2025-07-01",
    }
    await _execute_approved_write(payload, session)
    await session.commit()
    # Only the 2026-01-01 row should remain
    assert await _count(session, "TSLA") == 1
    close = (await session.execute(
        text("SELECT close FROM demo_prices WHERE ticker='TSLA'")
    )).scalar()
    assert close == 120.0


# ---------------------------------------------------------------------------
# BACKFILL
# ---------------------------------------------------------------------------


@pytest.mark.asyncio
async def test_execute_backfill_inserts_all_rows(session):
    rows = [
        {"date": "2026-03-01", "ticker": "NVDA", "close": 180.0,
         "returns": 0.0, "pnl": 0.0},
        {"date": "2026-03-02", "ticker": "NVDA", "close": 182.0,
         "returns": 0.011, "pnl": 200.0},
        {"date": "2026-03-03", "ticker": "NVDA", "close": 179.0,
         "returns": -0.016, "pnl": -100.0},
    ]
    payload = {
        "operation": "backfill",
        "ticker": "NVDA",
        "rows": rows,
    }
    await _execute_approved_write(payload, session)
    await session.commit()
    assert await _count(session, "NVDA") == 3


@pytest.mark.asyncio
async def test_execute_backfill_skips_duplicate_rows(session):
    await _seed_row(session, "NVDA", "2026-03-01", 180.0)
    rows = [
        {"date": "2026-03-01", "ticker": "NVDA", "close": 999.0,
         "returns": 0.0, "pnl": 0.0},
        {"date": "2026-03-02", "ticker": "NVDA", "close": 182.0,
         "returns": 0.011, "pnl": 200.0},
    ]
    payload = {"operation": "backfill", "ticker": "NVDA", "rows": rows}
    await _execute_approved_write(payload, session)
    await session.commit()
    assert await _count(session, "NVDA") == 2
    # Original close not overwritten
    close = (await session.execute(
        text("SELECT close FROM demo_prices "
             "WHERE ticker='NVDA' AND date='2026-03-01'")
    )).scalar()
    assert close == 180.0


@pytest.mark.asyncio
async def test_execute_backfill_empty_rows_is_noop(session):
    payload = {"operation": "backfill", "ticker": "NVDA", "rows": []}
    await _execute_approved_write(payload, session)
    await session.commit()
    assert await _count(session, "NVDA") == 0
