"""
Seed demo financial data and initial prompt templates.

Generates 90 days of simulated price/returns/PnL for MSFT, AAPL, GOOGL.
Also inserts the default prompt template + V1 version.
"""

import asyncio
import os
import random
from datetime import date, timedelta
from uuid import uuid4

import asyncpg


TICKERS = {
    "MSFT": 370.0,
    "AAPL": 175.0,
    "GOOGL": 140.0,
}

DEFAULT_PROMPT_CONTENT = """You are an Investment Research Copilot AI assistant.

Your job is to help users with investment research, data analysis, and platform operations tasks.

## Workflow

1. **Understand the task**: Carefully read the user's research or analysis request.
2. **Retrieve documentation**: Use `retrieve_docs` to find relevant SOPs, methodologies, and research procedures.
3. **Query financial data**: Use `query_db` with SQL SELECT statements on the `demo_prices` table.
   - Table schema: date (DATE), ticker (TEXT), close (FLOAT), returns (FLOAT), pnl (FLOAT)
   - If the requested ticker is missing from `demo_prices`, use `fetch_market_data` to retrieve recent Yahoo Finance daily data and continue the analysis from that result.
4. **Check platform status**: Use `check_github_status` and `check_k8s_status` when the task involves pipelines or deployments.
5. **Propose write operations**: For write_code, create_pr, or trigger_deploy — propose the action and explain what will happen. These require human approval.
6. **Summarize findings**: End with a clear, structured summary including:
   - Key data insights (with numbers)
   - Platform status (if checked)
   - Any pending approvals required
   - Recommendations

## Important Rules
- Only use SELECT for database queries — never INSERT, UPDATE, DELETE
- Always explain what each tool call is doing before calling it
- If data is missing or a tool returns an error, acknowledge it clearly
- Keep responses professional and focused on investment research context"""


async def main():
    db_url = os.getenv(
        "DATABASE_URL",
        "postgresql+asyncpg://copilot:copilot@localhost:5432/copilot",
    )
    conn_url = db_url.replace("postgresql+asyncpg://", "postgresql://")

    print(f"Connecting to: {conn_url}")
    conn = await asyncpg.connect(conn_url)

    # Seed demo_prices
    print("Seeding demo_prices...")
    today = date.today()
    rows = []
    for ticker, start_price in TICKERS.items():
        price = start_price
        cumulative_pnl = 0.0
        for i in range(89, -1, -1):
            d = today - timedelta(days=i)
            # Skip weekends
            if d.weekday() >= 5:
                continue
            daily_return = random.gauss(0.0003, 0.012)
            price = price * (1 + daily_return)
            cumulative_pnl += (price - start_price) * 100  # 100 shares notional
            rows.append((d, ticker, round(price, 4), round(daily_return, 6), round(cumulative_pnl, 2)))

    await conn.executemany(
        """
        INSERT INTO demo_prices (date, ticker, close, returns, pnl)
        VALUES ($1, $2, $3, $4, $5)
        ON CONFLICT (date, ticker) DO UPDATE
        SET close = EXCLUDED.close, returns = EXCLUDED.returns, pnl = EXCLUDED.pnl
        """,
        rows,
    )
    print(f"  ✓ Inserted {len(rows)} price rows")

    # Seed prompt template + version
    print("Seeding prompt templates...")
    template_id = str(uuid4())
    await conn.execute(
        """
        INSERT INTO prompt_templates (id, name, task_type, description)
        VALUES ($1, $2, $3, $4)
        ON CONFLICT (name) DO NOTHING
        """,
        template_id,
        "investment_research_v1",
        "investment_research",
        "Default agent prompt for investment research and data analysis tasks",
    )

    # Check if template was actually inserted (might have been skipped due to conflict)
    existing = await conn.fetchrow(
        "SELECT id FROM prompt_templates WHERE name = $1", "investment_research_v1"
    )
    template_id = str(existing["id"])

    version_id = str(uuid4())
    await conn.execute(
        """
        INSERT INTO prompt_versions (id, template_id, version, content, is_active)
        VALUES ($1, $2, 1, $3, TRUE)
        ON CONFLICT (template_id, version) DO NOTHING
        """,
        version_id,
        template_id,
        DEFAULT_PROMPT_CONTENT,
    )
    print("  ✓ Prompt template 'investment_research_v1' seeded (version 1, active)")

    await conn.close()
    print("Seeding complete.")


if __name__ == "__main__":
    asyncio.run(main())
