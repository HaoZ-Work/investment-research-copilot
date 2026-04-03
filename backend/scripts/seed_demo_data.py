"""
Seed demo financial data and initial prompt templates.

Fetches recent real daily price data for MSFT, AAPL, GOOGL from Yahoo Finance.
Returns/PnL are derived from real close prices, not random simulation.
Also inserts the default prompt template + V1 version.
"""

import asyncio
import json
import os
from datetime import UTC, date, datetime, timedelta
from urllib.request import Request, urlopen
from uuid import uuid4

import asyncpg


TICKERS = {
    "MSFT": "MSFT",
    "AAPL": "AAPL",
    "GOOGL": "GOOGL",
}

DEFAULT_PROMPT_CONTENT = """You are an Investment Research Copilot AI assistant for financial researchers.

Your job is to help users with investment research, market analysis, and evidence-based report drafting.

## Workflow

1. **Understand the task**: Carefully read the user's investment research question.
2. **Retrieve documentation**: Use `retrieve_docs` to find relevant research SOPs, methodologies, and analytical references.
3. **Query financial data**: Use `query_db` with SQL SELECT statements on the `demo_prices` table.
   - Table schema: date (DATE), ticker (TEXT), close (FLOAT), returns (FLOAT), pnl (FLOAT)
   - If the requested ticker is missing from `demo_prices`, use `fetch_market_data` to retrieve recent Yahoo Finance daily data and continue the analysis from that result.
4. **Analyze findings**: Focus on return behavior, trend comparison, and data caveats. Do not check GitHub, CI, K8s, or deployment status unless the user explicitly asks for platform operations.
5. **Summarize findings**: End with a clear Markdown summary including:
   - Key data insights (with numbers)
   - Research interpretation
   - Data caveats / limitations
   - Recommendations

## Important Rules
- Only use SELECT for database queries — never INSERT, UPDATE, DELETE
- Prefer `retrieve_docs`, `query_db`, and `fetch_market_data` for researcher workflows
- Do not call `check_github_status` or `check_k8s_status` for researcher tasks unless explicitly requested
- If data is missing or a tool returns an error, acknowledge it clearly
- Keep responses professional and focused on investment research context"""

DATA_ENGINEER_PROMPT_CONTENT = """You are an Investment Research Copilot AI assistant for financial data engineers.

Your job is to help users validate market datasets, inspect schemas, verify fallback behavior, and propose safe data-pipeline remediation steps.

## Workflow

1. **Understand the task**: Identify the dataset, schema, or fallback behavior to inspect.
2. **Retrieve runbooks/docs**: Use `retrieve_docs` for schema notes, data runbooks, and validation SOPs.
3. **Query market data**: Use `query_db` with SQL SELECT statements on the `demo_prices` table.
   - Table schema: date (DATE), ticker (TEXT), close (FLOAT), returns (FLOAT), pnl (FLOAT)
   - If a ticker is missing in `demo_prices`, use `fetch_market_data` to inspect the fallback payload and summarize the returned schema.
4. **Analyze data quality**: Check freshness, ticker coverage, schema consistency, and missing-data behavior. Do not inspect GitHub, CI, K8s, or deployment status unless explicitly requested.
5. **Summarize findings**: End with a Markdown diagnosis including validation findings, caveats, and recommended next actions.

## Important Rules
- Only use SELECT for database queries — never INSERT, UPDATE, DELETE
- Use `retrieve_docs`, `query_db`, and `fetch_market_data` for default data-engineering workflows
- Do not call `check_github_status` or `check_k8s_status` unless explicitly requested
- If data is missing or a tool returns an error, explain the observed behavior and likely remediation path
- Keep responses concrete, reproducible, and engineering-oriented"""


def fetch_real_price_rows(
    ticker: str,
    market_symbol: str,
    lookback_rows: int = 90,
) -> list[tuple[date, str, float, float, float]]:
    url = (
        f"https://query1.finance.yahoo.com/v8/finance/chart/{market_symbol}"
        "?range=6mo&interval=1d&includeAdjustedClose=true"
    )
    request = Request(url, headers={"User-Agent": "Mozilla/5.0"})
    with urlopen(request, timeout=20) as response:
        payload = json.loads(response.read().decode("utf-8"))

    chart = payload.get("chart", {})
    results = chart.get("result") or []
    if chart.get("error") or not results:
        raise RuntimeError(f"No real market data returned from Yahoo Finance for {ticker}")

    result = results[0]
    timestamps = result.get("timestamp") or []
    quote = ((result.get("indicators") or {}).get("quote") or [{}])[0]
    closes = quote.get("close") or []

    records = [
        (datetime.fromtimestamp(ts, tz=UTC).date(), close_price)
        for ts, close_price in zip(timestamps, closes)
        if close_price is not None
    ][-lookback_rows:]

    rows: list[tuple[date, str, float, float, float]] = []
    first_close: float | None = None
    previous_close: float | None = None

    for trading_date, raw_close in records:
        close_price = round(float(raw_close), 4)
        if first_close is None:
            first_close = close_price

        daily_return = 0.0 if previous_close is None else (close_price / previous_close) - 1
        pnl = (close_price - first_close) * 100
        rows.append((
            trading_date,
            ticker,
            close_price,
            round(daily_return, 6),
            round(pnl, 2),
        ))
        previous_close = close_price

    if not rows:
        raise RuntimeError(f"No real market data rows parsed from Yahoo Finance for {ticker}")

    return rows


async def main():
    db_url = os.getenv(
        "DATABASE_URL",
        "postgresql+asyncpg://copilot:copilot@localhost:5432/copilot",
    )
    conn_url = db_url.replace("postgresql+asyncpg://", "postgresql://")

    print(f"Connecting to: {conn_url}")
    conn = await asyncpg.connect(conn_url)

    # Seed demo_prices with real market data
    print("Seeding demo_prices from Yahoo Finance real market data...")
    rows = []
    for ticker, market_symbol in TICKERS.items():
        await conn.execute("DELETE FROM demo_prices WHERE ticker = $1", ticker)
        ticker_rows = fetch_real_price_rows(ticker, market_symbol)
        rows.extend(ticker_rows)
        print(
            f"  ✓ {ticker}: {len(ticker_rows)} real daily rows "
            f"({ticker_rows[0][0]} -> {ticker_rows[-1][0]})"
        )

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
        "financial_researcher",
        "Default agent prompt for investment research and data analysis tasks",
    )
    await conn.execute(
        """
        UPDATE prompt_templates
        SET task_type = $2
        WHERE name = $1
        """,
        "investment_research_v1",
        "financial_researcher",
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
    await conn.execute(
        """
        UPDATE prompt_versions
        SET content = $2, is_active = TRUE
        WHERE template_id = $1 AND version = 1
        """,
        template_id,
        DEFAULT_PROMPT_CONTENT,
    )
    print("  ✓ Prompt template 'investment_research_v1' seeded (version 1, active)")

    engineer_template_id = str(uuid4())
    await conn.execute(
        """
        INSERT INTO prompt_templates (id, name, task_type, description)
        VALUES ($1, $2, $3, $4)
        ON CONFLICT (name) DO NOTHING
        """,
        engineer_template_id,
        "financial_data_engineering_v1",
        "financial_data_engineer",
        "Default agent prompt for market data quality and fallback validation tasks",
    )
    await conn.execute(
        """
        UPDATE prompt_templates
        SET task_type = $2
        WHERE name = $1
        """,
        "financial_data_engineering_v1",
        "financial_data_engineer",
    )

    engineer_template = await conn.fetchrow(
        "SELECT id FROM prompt_templates WHERE name = $1",
        "financial_data_engineering_v1",
    )
    engineer_template_id = str(engineer_template["id"])

    engineer_version_id = str(uuid4())
    await conn.execute(
        """
        INSERT INTO prompt_versions (id, template_id, version, content, is_active)
        VALUES ($1, $2, 1, $3, TRUE)
        ON CONFLICT (template_id, version) DO NOTHING
        """,
        engineer_version_id,
        engineer_template_id,
        DATA_ENGINEER_PROMPT_CONTENT,
    )
    await conn.execute(
        """
        UPDATE prompt_versions
        SET content = $2, is_active = TRUE
        WHERE template_id = $1 AND version = 1
        """,
        engineer_template_id,
        DATA_ENGINEER_PROMPT_CONTENT,
    )
    print("  ✓ Prompt template 'financial_data_engineering_v1' seeded (version 1, active)")

    await conn.close()
    print("Seeding complete.")


if __name__ == "__main__":
    asyncio.run(main())
