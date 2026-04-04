"""
Seed demo financial data and initial prompt templates.

Fetches recent real daily price data for MSFT, AAPL, GOOGL from Yahoo Finance.
Returns/PnL are derived from real close prices, not random simulation.
Also inserts the default prompt template + V1 version.
"""

import asyncio
import json
import os
import sys
from datetime import UTC, date, datetime
from pathlib import Path
from urllib.request import Request, urlopen
from uuid import uuid4

import asyncpg

sys.path.append(str(Path(__file__).resolve().parents[1]))
from app.knowledge.service import chunk_markdown, format_vector
from app.services.embedding_provider import embed_texts, tokenize_text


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
3. **Inspect dataset catalog**: Before querying a dataset table directly, call `get_dataset_catalog(table_name)` to inspect business semantics, field descriptions, owner role, freshness status, and ticker coverage when available.
4. **Inspect physical schema and query market data**: Use `describe_table(table_name)` for physical schema, then use `query_db` with SQL SELECT statements on the `demo_prices` table.
   - Table schema: date (DATE), ticker (TEXT), close (FLOAT), returns (FLOAT), pnl (FLOAT)
   - If a ticker is missing in `demo_prices`, use `fetch_market_data` to inspect the fallback payload and summarize the returned schema.
5. **Analyze data quality**: Check freshness, ticker coverage, schema consistency, and missing-data behavior. Do not inspect GitHub, CI, K8s, or deployment status unless explicitly requested.
6. **Copilot self-check**: If the user explicitly asks for local Copilot deployment self-check, call `check_copilot_k8s_status` with no namespace argument and only inspect the tool's fixed local Copilot namespace.
7. **Summarize findings**: End with a Markdown diagnosis including validation findings, platform health findings if requested, caveats, and recommended next actions.

## Important Rules
- Only use SELECT for database queries — never INSERT, UPDATE, DELETE
- Use `retrieve_docs`, `get_dataset_catalog`, `describe_table`, `query_db`, and `fetch_market_data` for default data-engineering workflows; use `check_copilot_k8s_status` only for explicit local Copilot self-check requests
- Do not call `check_github_status` or `check_k8s_status` unless explicitly requested
- If data is missing or a tool returns an error, explain the observed behavior and likely remediation path
- Keep responses concrete, reproducible, and engineering-oriented"""

TASK_TEMPLATE_SPECS = [
    {
        "name": "MSFT 30D investment research memo",
        "task_type": "financial_researcher",
        "prompt_kind": "task_template",
        "description": "Research memo template for single-name performance and risk review",
        "content": (
            "Write a concise Markdown investment memo for MSFT over the past 30 trading days. "
            "First retrieve relevant research SOPs, then query demo_prices for MSFT close/returns/PnL, "
            "and end with a final summary covering trend observations, return/PnL interpretation, risks, "
            "and data caveats. Do not check GitHub, CI, K8s, or deployment status."
        ),
    },
    {
        "name": "AAPL vs GOOGL 60D relative return review",
        "task_type": "financial_researcher",
        "prompt_kind": "task_template",
        "description": "Pairwise relative performance template for two listed equities",
        "content": (
            "Compare AAPL and GOOGL over the past 60 trading days. Use retrieve_docs for research "
            "methodology context, query demo_prices for both tickers, compare close trends, returns, "
            "and PnL behavior, and produce a Markdown summary with relative strength, drawdown-style "
            "observations, and recommended follow-up analysis. Do not inspect platform or deployment status."
        ),
    },
    {
        "name": "demo_prices freshness and ticker coverage audit",
        "task_type": "financial_data_engineer",
        "prompt_kind": "task_template",
        "description": "Data-quality checklist for freshness, row counts, and ticker coverage",
        "content": (
            "Audit whether demo_prices is fresh and analytically trustworthy. Retrieve relevant data "
            "runbooks, run SQL SELECT checks for max(date), row counts, and ticker coverage across "
            "MSFT/AAPL/GOOGL, and return a Markdown data-quality summary with findings, caveats, and "
            "recommended next actions. Do not inspect GitHub, CI, K8s, or deployment status."
        ),
    },
    {
        "name": "NVDA missing-data fallback verification",
        "task_type": "financial_data_engineer",
        "prompt_kind": "task_template",
        "description": "Fallback-path verification template for tickers absent from demo_prices",
        "content": (
            "Verify the missing-data fallback path for NVDA. Query demo_prices for recent NVDA rows first; "
            "if no rows are returned, use fetch_market_data to pull recent real market prices, inspect the "
            "returned row schema, and summarize how the fallback behaved and what controlled pipeline change "
            "you would propose after approval."
        ),
    },
    {
        "name": "Copilot k3s self-check",
        "task_type": "financial_data_engineer",
        "prompt_kind": "task_template",
        "description": "Namespace-scoped self-check for this Copilot deployment on local k3s",
        "content": (
            "Inspect the local Investment Research Copilot deployment in its fixed Kubernetes namespace. "
            "Call check_copilot_k8s_status, then return a concise Markdown incident-style report covering "
            "overall status, backend/frontend/postgres pod readiness and restart counts, services, PVC "
            "binding, warning events, backend /health reachability, key risks, root-cause hypotheses if "
            "any, and recommended next actions."
        ),
    },
]

KNOWLEDGE_DOCUMENT_SPECS = [
    {
        "title": "Single-Name 30D Investment Memo SOP",
        "role_profile": "financial_researcher",
        "knowledge_scope": "research_methodology",
        "tags": ["single-name", "memo", "returns"],
        "content_md": """# Single-Name 30D Investment Memo SOP

For a 30 trading day single-name memo, structure the output in four sections:

- **Performance Snapshot**: start/end close, cumulative return, and key inflection dates.
- **PnL Interpretation**: explain whether PnL drift follows price action and call out any scale assumptions.
- **Risk Notes**: mention drawdown-like behavior, regime shifts, and event windows that need further review.
- **Data Caveats**: state whether the data came from `demo_prices` or `fetch_market_data`, and mention if the sample window is short.

Use one concise conclusion paragraph and avoid platform health discussion unless the user explicitly asks for infrastructure diagnostics.""",
    },
    {
        "title": "Relative Return Comparison Checklist",
        "role_profile": "financial_researcher",
        "knowledge_scope": "market_metrics",
        "tags": ["relative-performance", "comparison", "equities"],
        "content_md": """# Relative Return Comparison Checklist

When comparing two equities over the same window, evaluate:

- cumulative return ranking and start/end close levels;
- trend persistence versus short reversals;
- whether one ticker has visibly larger PnL swings under the same notional convention;
- caveats from non-synchronized missing rows or fallback data.

The summary should name the stronger ticker, explain why, and suggest one next-step analysis such as volatility, event attribution, or longer horizon review.""",
    },
    {
        "title": "demo_prices Data Dictionary",
        "role_profile": "financial_data_engineer",
        "knowledge_scope": "data_dictionary",
        "tags": ["schema", "demo_prices", "market-data"],
        "content_md": """# demo_prices Data Dictionary

`demo_prices` stores daily market bars used by the copilot demo.

- `date`: trading date.
- `ticker`: uppercase stock ticker.
- `close`: daily close price from Yahoo Finance ingestion.
- `returns`: day-over-day close return derived from adjacent real close values.
- `pnl`: cumulative PnL proxy in USD under a fixed 100-share notional assumption.

Expected checks include row counts by ticker, max(date) freshness, duplicate primary keys, and whether a requested ticker is absent from local storage.""",
    },
    {
        "title": "Missing Ticker Fallback Runbook",
        "role_profile": "financial_data_engineer",
        "knowledge_scope": "data_quality_runbook",
        "tags": ["fallback", "freshness", "yahoo-finance"],
        "content_md": """# Missing Ticker Fallback Runbook

If a ticker is absent from `demo_prices`, first confirm with a `SELECT COUNT(*)` query for that ticker.

If zero rows are returned, call `fetch_market_data` to inspect recent Yahoo Finance rows and verify the payload contains `date`, `ticker`, `close`, `returns`, and `pnl`.

In the final diagnosis, clearly separate observed fallback behavior from any recommended write-path remediation. Do not propose direct table mutation unless the user asks for an approved pipeline change.""",
    },
]

DATASET_CATALOG_SPECS = [
    {
        "table_name": "demo_prices",
        "display_name": "Demo Prices",
        "description": (
            "Daily stock close, return, and cumulative PnL proxy data used by "
            "research and data-quality workflows."
        ),
        "owner_role": "financial_data_engineer",
        "business_domain": "market_data",
        "field_descriptions": {
            "date": "Trading date for the daily bar.",
            "ticker": "Uppercase equity ticker symbol.",
            "close": "Daily close price sourced from Yahoo Finance.",
            "returns": "Day-over-day close-to-close return derived from real close prices.",
            "pnl": "Cumulative PnL proxy in USD under a fixed 100-share notional assumption.",
        },
        "default_time_column": "date",
        "default_entity_column": "ticker",
    },
]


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

    print("Seeding dataset catalog metadata...")
    for dataset_spec in DATASET_CATALOG_SPECS:
        await upsert_dataset_catalog(conn=conn, **dataset_spec)
        print(f"  ✓ Dataset '{dataset_spec['table_name']}' metadata seeded")

    # Seed prompt templates + versions
    print("Seeding prompt templates...")
    await upsert_prompt_seed(
        conn=conn,
        name="investment_research_v1",
        task_type="financial_researcher",
        prompt_kind="role_prompt",
        description="Default system prompt for investment research workflows",
        content=DEFAULT_PROMPT_CONTENT,
    )
    print("  ✓ Role prompt 'investment_research_v1' seeded (version 1, active)")

    await upsert_prompt_seed(
        conn=conn,
        name="financial_data_engineering_v1",
        task_type="financial_data_engineer",
        prompt_kind="role_prompt",
        description="Default system prompt for data quality and fallback validation workflows",
        content=DATA_ENGINEER_PROMPT_CONTENT,
    )
    print("  ✓ Role prompt 'financial_data_engineering_v1' seeded (version 1, active)")

    for task_template in TASK_TEMPLATE_SPECS:
        await upsert_prompt_seed(conn=conn, **task_template)
        print(f"  ✓ Task template '{task_template['name']}' seeded (version 1, active)")

    print("Seeding knowledge documents...")
    for knowledge_doc in KNOWLEDGE_DOCUMENT_SPECS:
        chunk_count = await upsert_knowledge_document(conn=conn, **knowledge_doc)
        print(f"  ✓ Knowledge doc '{knowledge_doc['title']}' seeded ({chunk_count} chunks)")

    await conn.close()
    print("Seeding complete.")


async def upsert_prompt_seed(
    conn: asyncpg.Connection,
    name: str,
    task_type: str,
    prompt_kind: str,
    description: str,
    content: str,
) -> None:
    seed_template_id = str(uuid4())
    await conn.execute(
        """
        INSERT INTO prompt_templates (id, name, task_type, prompt_kind, description)
        VALUES ($1, $2, $3, $4, $5)
        ON CONFLICT (name) DO NOTHING
        """,
        seed_template_id,
        name,
        task_type,
        prompt_kind,
        description,
    )
    await conn.execute(
        """
        UPDATE prompt_templates
        SET task_type = $2, prompt_kind = $3, description = $4
        WHERE name = $1
        """,
        name,
        task_type,
        prompt_kind,
        description,
    )

    existing = await conn.fetchrow("SELECT id FROM prompt_templates WHERE name = $1", name)
    template_id = str(existing["id"])

    seed_version_id = str(uuid4())
    await conn.execute(
        """
        INSERT INTO prompt_versions (id, template_id, version, content, is_active)
        VALUES ($1, $2, 1, $3, TRUE)
        ON CONFLICT (template_id, version) DO NOTHING
        """,
        seed_version_id,
        template_id,
        content,
    )
    await conn.execute(
        """
        UPDATE prompt_versions
        SET content = $2, is_active = TRUE
        WHERE template_id = $1 AND version = 1
        """,
        template_id,
        content,
    )


async def upsert_knowledge_document(
    conn: asyncpg.Connection,
    title: str,
    role_profile: str,
    knowledge_scope: str,
    tags: list[str],
    content_md: str,
) -> int:
    doc_id = await conn.fetchval(
        """
        INSERT INTO knowledge_documents (
            id, title, content_md, role_profile, knowledge_scope,
            tags, status, created_at, updated_at, indexed_at
        )
        VALUES ($1, $2, $3, $4, $5, $6::jsonb, 'published', NOW(), NOW(), NOW())
        ON CONFLICT (title) DO UPDATE
        SET content_md = EXCLUDED.content_md,
            role_profile = EXCLUDED.role_profile,
            knowledge_scope = EXCLUDED.knowledge_scope,
            tags = EXCLUDED.tags,
            status = 'published',
            updated_at = NOW(),
            indexed_at = NOW()
        RETURNING id
        """,
        str(uuid4()),
        title,
        content_md,
        role_profile,
        knowledge_scope,
        json.dumps(tags),
    )

    await conn.execute("DELETE FROM knowledge_chunks WHERE document_id = $1", doc_id)
    chunks = chunk_markdown(content_md)
    embedding_batch = embed_texts([
        f"{title}\n{chunk_text}"
        for chunk_text in chunks
    ])
    chunk_rows = [
        (
            str(uuid4()),
            doc_id,
            role_profile,
            knowledge_scope,
            chunk_index,
            chunk_text,
            " ".join(tokenize_text(f"{title}\n{chunk_text}")),
            format_vector(embedding_batch.vectors[chunk_index]),
            embedding_batch.provider,
            embedding_batch.model,
            embedding_batch.dim,
        )
        for chunk_index, chunk_text in enumerate(chunks)
    ]
    if chunk_rows:
        await conn.executemany(
            """
            INSERT INTO knowledge_chunks (
                id, document_id, role_profile, knowledge_scope,
                chunk_index, chunk_text, token_text, embedding,
                embedding_provider, embedding_model, embedding_dim,
                created_at
            )
            VALUES (
                $1, $2, $3, $4, $5, $6, $7, CAST($8 AS vector),
                $9, $10, $11, NOW()
            )
            """,
            chunk_rows,
        )
    return len(chunk_rows)


async def upsert_dataset_catalog(
    conn: asyncpg.Connection,
    table_name: str,
    display_name: str,
    description: str,
    owner_role: str,
    business_domain: str,
    field_descriptions: dict[str, str],
    default_time_column: str,
    default_entity_column: str,
) -> None:
    await conn.execute(
        """
        INSERT INTO dataset_catalog (
            table_name, display_name, description, owner_role, business_domain,
            field_descriptions, default_time_column, default_entity_column,
            created_at, updated_at
        )
        VALUES ($1, $2, $3, $4, $5, $6::jsonb, $7, $8, NOW(), NOW())
        ON CONFLICT (table_name) DO UPDATE
        SET display_name = EXCLUDED.display_name,
            description = EXCLUDED.description,
            owner_role = EXCLUDED.owner_role,
            business_domain = EXCLUDED.business_domain,
            field_descriptions = EXCLUDED.field_descriptions,
            default_time_column = EXCLUDED.default_time_column,
            default_entity_column = EXCLUDED.default_entity_column,
            updated_at = NOW()
        """,
        table_name,
        display_name,
        description,
        owner_role,
        business_domain,
        json.dumps(field_descriptions),
        default_time_column,
        default_entity_column,
    )


if __name__ == "__main__":
    asyncio.run(main())
