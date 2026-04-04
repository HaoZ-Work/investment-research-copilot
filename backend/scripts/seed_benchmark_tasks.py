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
        "title": "MSFT 30天收益分析",
        "input_text": (
            "分析 MSFT 过去 30 天的收益率表现，计算统计指标（平均收益率、波动率、"
            "最大回撤、累计 PnL），并生成简洁的分析总结。"
        ),
        "role_profile": "financial_researcher",
        "notes": "预期工具调用：get_price_stats 或 query_db，最终返回统计数字和文字总结",
    },
    {
        "title": "demo_prices 数据质量检查",
        "input_text": (
            "检查 demo_prices 表的数据新鲜度，然后检测 AAPL 近 30 天是否有缺失的交易日，"
            "给出数据完整性报告。"
        ),
        "role_profile": "financial_data_engineer",
        "notes": "预期工具调用：check_data_freshness、get_missing_dates",
    },
    {
        "title": "MSFT vs AAPL 相关性与异常检测",
        "input_text": (
            "对比 MSFT 和 AAPL 过去 30 天的收益率相关性，同时找出 MSFT 近期收益率异常日期（Z-score 超过 2）。"
        ),
        "role_profile": "financial_researcher",
        "notes": "预期工具调用：compare_tickers、detect_price_anomalies",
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
