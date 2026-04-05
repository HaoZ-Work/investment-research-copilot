"""
Seed benchmark tasks for Prompt Eval.

Inserts 3 fixed benchmark tasks that cover different tool-call paths:
1. MSFT return analysis  → get_price_stats / query_db
2. Data quality check    → check_data_freshness / get_missing_dates
3. Multi-asset compare   → compare_tickers / detect_price_anomalies

Safe to run multiple times (skips existing by title).
"""

import asyncio
import os
import sys
from datetime import datetime
from pathlib import Path
from uuid import uuid4

import asyncpg

sys.path.append(str(Path(__file__).resolve().parents[1]))

DATABASE_URL = os.environ.get(
    "DATABASE_URL",
    "postgresql://copilot:copilot@localhost:5432/copilot",
).replace("postgresql+asyncpg://", "postgresql://").replace("postgres+asyncpg://", "postgresql://")

BENCHMARK_TASKS = [
    {
        "title": "MSFT 30-day return analysis",
        "input_text": (
            "Analyze MSFT performance over the past 30 trading days. "
            "Compute summary statistics including average return, volatility, "
            "maximum drawdown, and cumulative PnL, then produce a concise "
            "analytical summary."
        ),
        "role_profile": "financial_researcher",
        "notes": (
            "Expected tool calls: get_price_stats or query_db; "
            "final output should include statistics and a concise summary."
        ),
    },
    {
        "title": "demo_prices data quality check",
        "input_text": (
            "Check the freshness of the demo_prices table, then verify whether "
            "AAPL has any missing trading days over the past 30 days. "
            "Return a short data integrity report."
        ),
        "role_profile": "financial_data_engineer",
        "notes": (
            "Expected tool calls: check_data_freshness and get_missing_dates."
        ),
    },
    {
        "title": "MSFT vs AAPL correlation and anomaly check",
        "input_text": (
            "Compare the return correlation between MSFT and AAPL over the "
            "past 30 days, and identify recent MSFT return anomaly dates "
            "where the Z-score exceeds 2."
        ),
        "role_profile": "financial_researcher",
        "notes": (
            "Expected tool calls: compare_tickers and detect_price_anomalies."
        ),
    },
]


async def main() -> None:
    conn = await asyncpg.connect(DATABASE_URL)
    try:
        inserted = 0
        skipped = 0
        for task in BENCHMARK_TASKS:
            existing = await conn.fetchval(
                "SELECT id FROM benchmark_tasks WHERE title = $1", task["title"]
            )
            if existing:
                skipped += 1
                continue
            await conn.execute(
                """
                INSERT INTO benchmark_tasks (id, title, input_text, role_profile, notes, created_at)
                VALUES ($1, $2, $3, $4, $5, $6)
                """,
                uuid4(),
                task["title"],
                task["input_text"],
                task["role_profile"],
                task["notes"],
                datetime.utcnow(),
            )
            inserted += 1

        print(f"Benchmark tasks: {inserted} inserted, {skipped} skipped (already exist)")
    finally:
        await conn.close()


if __name__ == "__main__":
    asyncio.run(main())
