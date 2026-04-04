"""
Database tools for the Investment Research Copilot agent.

Read-only tools execute immediately.
Write tools (insert_price_data, delete_prices) raise WriteToolError
and are routed to the ApprovalRequest flow.
"""

import math
import re
from datetime import UTC, date, datetime, timedelta
from typing import Any

from sqlalchemy import text

from app.db.database import AsyncSessionLocal
from app.tools.write_tool_error import WriteToolError

_TABLE_NAME_RE = re.compile(r"^[a-zA-Z0-9_]+$")

# ---------------------------------------------------------------------------
# Tool Guardrails — query_db security policy
# ---------------------------------------------------------------------------

# Tables the agent is allowed to SELECT from via query_db.
# Internal operational tables (prompt_versions, agent_runs, approval_requests,
# etc.) are intentionally excluded — they contain system internals and audit
# trails that the LLM should not be able to read directly.
QUERYABLE_TABLES: frozenset[str] = frozenset({
    "demo_prices",
    "dataset_catalog",
    "knowledge_documents",
    "knowledge_chunks",
    "benchmark_tasks",
})

# SQL keywords that are never permitted, even inside a SELECT.
# Covers: DML writes, DDL, privilege escalation, dangerous PG functions,
# system catalog access, and sleep/timing attacks.
_BLOCKED_KEYWORDS: tuple[str, ...] = (
    "DROP", "TRUNCATE", "DELETE", "UPDATE", "INSERT",
    "CREATE", "ALTER", "GRANT", "REVOKE",
    "EXECUTE", "EXEC", "CALL",
    "PG_SLEEP", "PG_READ_FILE", "PG_WRITE_FILE", "PG_STAT_FILE",
    "PG_LS_DIR", "PG_EXEC", "COPY",
    "INFORMATION_SCHEMA", "PG_CATALOG",
    "INTO OUTFILE", "LOAD_FILE",
)

# Regex to extract bare table names after FROM / JOIN keywords.
_FROM_RE = re.compile(
    r"\b(?:FROM|JOIN)\s+([a-zA-Z0-9_]+)", re.IGNORECASE
)


def _check_query_guardrails(sql: str) -> str | None:
    """
    Validate a SQL string against the query_db security policy.

    Returns an error string if the query is rejected, or None if allowed.
    Checks (in order):
      1. Must start with SELECT
      2. No blocked keywords (case-insensitive, whole-word)
      3. All referenced tables must be in QUERYABLE_TABLES
    """
    stripped = sql.strip()
    upper = stripped.upper()

    # 1. SELECT-only enforcement
    if not upper.startswith("SELECT"):
        return "Only SELECT statements are permitted."

    # 2. Blocked keyword scan — whole-word match to avoid false positives
    for kw in _BLOCKED_KEYWORDS:
        pattern = r"\b" + re.escape(kw) + r"\b"
        if re.search(pattern, upper):
            return (
                f"Query contains forbidden keyword '{kw}'. "
                "Only read-only SELECT on approved tables is allowed."
            )

    # 3. Table whitelist — extract all FROM/JOIN targets
    referenced = {m.group(1).lower() for m in _FROM_RE.finditer(stripped)}
    blocked_tables = referenced - {t.lower() for t in QUERYABLE_TABLES}
    if blocked_tables:
        return (
            f"Access denied: table(s) {sorted(blocked_tables)} are not in "
            f"the queryable whitelist. Allowed tables: "
            f"{sorted(QUERYABLE_TABLES)}."
        )

    return None  # all checks passed


# Tables → (date column, stale threshold in days)
_FRESHNESS_CONFIG: dict[str, tuple[str, int]] = {
    "demo_prices": ("date", 3),
    "tasks": ("created_at", 7),
    "agent_runs": ("created_at", 7),
    "tool_calls": ("started_at", 7),
    "approval_requests": ("created_at", 7),
    "prompt_versions": ("created_at", 30),
    "prompt_templates": ("created_at", 30),
}


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------

def _safe_table(table_name: str) -> str:
    """Validate table name is alphanumeric/underscore only."""
    if not _TABLE_NAME_RE.match(table_name):
        raise ValueError(f"Invalid table name: {table_name!r}")
    return table_name


def _pearson(xs: list[float], ys: list[float]) -> float | None:
    """Pearson correlation coefficient, pure Python."""
    n = len(xs)
    if n < 2:
        return None
    mean_x = sum(xs) / n
    mean_y = sum(ys) / n
    num = sum((x - mean_x) * (y - mean_y) for x, y in zip(xs, ys))
    den_x = math.sqrt(sum((x - mean_x) ** 2 for x in xs))
    den_y = math.sqrt(sum((y - mean_y) ** 2 for y in ys))
    if den_x == 0 or den_y == 0:
        return None
    return round(num / (den_x * den_y), 4)


def _std(values: list[float]) -> float:
    if len(values) < 2:
        return 0.0
    mean = sum(values) / len(values)
    variance = sum((v - mean) ** 2 for v in values) / (len(values) - 1)
    return math.sqrt(variance)


def _max_drawdown(closes: list[float]) -> float:
    """Maximum percentage drawdown from peak."""
    if not closes:
        return 0.0
    peak = closes[0]
    max_dd = 0.0
    for c in closes:
        if c > peak:
            peak = c
        dd = (peak - c) / peak if peak > 0 else 0.0
        if dd > max_dd:
            max_dd = dd
    return round(max_dd, 6)


def _iso(v: Any) -> Any:
    """Serialise date/datetime to ISO string; pass other types through."""
    return v.isoformat() if isinstance(v, (date, datetime)) else v


def _ser(row: dict) -> dict:
    """Serialise all date/datetime values in a row dict."""
    return {k: _iso(v) for k, v in row.items()}


# ---------------------------------------------------------------------------
# Exploration tools
# ---------------------------------------------------------------------------

async def list_tables(**_: object) -> dict:
    """List all public tables in the database."""
    sql = (
        "SELECT table_name FROM information_schema.tables "
        "WHERE table_schema = 'public' ORDER BY table_name"
    )
    try:
        async with AsyncSessionLocal() as session:
            result = await session.execute(text(sql))
            tables = [row[0] for row in result]
            return {"tables": tables, "count": len(tables)}
    except Exception as exc:
        return {"error": str(exc), "tables": []}


async def describe_table(table_name: str) -> dict:
    """
    Describe a table: columns, types, row count, and 3 sample rows.

    Schema inspection is allowed for all tables (structural metadata only).
    Row data is included only for tables in QUERYABLE_TABLES; internal
    tables show schema but no sample rows.
    """
    try:
        tbl = _safe_table(table_name)
    except ValueError as e:
        return {"error": str(e)}

    is_queryable = tbl in QUERYABLE_TABLES

    col_sql = (
        "SELECT column_name, data_type, is_nullable, column_default "
        "FROM information_schema.columns "
        "WHERE table_schema = 'public' AND table_name = :tbl "
        "ORDER BY ordinal_position"
    )
    # tbl is validated — safe to interpolate
    count_sql = f"SELECT COUNT(*) FROM {tbl}"
    sample_sql = f"SELECT * FROM {tbl} LIMIT 3"

    try:
        async with AsyncSessionLocal() as session:
            cols_result = await session.execute(text(col_sql), {"tbl": tbl})
            columns = [
                {
                    "name": row[0],
                    "type": row[1],
                    "nullable": row[2] == "YES",
                    "default": row[3],
                }
                for row in cols_result
            ]
            count_result = await session.execute(text(count_sql))
            row_count = count_result.scalar()
            # Sample rows only for queryable (non-internal) tables
            if is_queryable:
                sample_result = await session.execute(text(sample_sql))
                sample_rows = [_ser(dict(r._mapping)) for r in sample_result]
            else:
                sample_rows = []

        return {
            "table": tbl,
            "columns": columns,
            "row_count": row_count,
            "sample": sample_rows,
            "queryable": is_queryable,
            "note": (
                None if is_queryable
                else "Schema inspection only — row data restricted for "
                     "internal tables. Use query_db on approved tables."
            ),
        }
    except Exception as exc:
        return {"error": str(exc), "table": table_name}


async def list_tickers(**_: object) -> dict:
    """List tickers in demo_prices with date ranges and day counts."""
    sql = (
        "SELECT ticker, COUNT(*) AS days, "
        "MIN(date) AS from_date, MAX(date) AS to_date "
        "FROM demo_prices GROUP BY ticker ORDER BY ticker"
    )
    try:
        async with AsyncSessionLocal() as session:
            result = await session.execute(text(sql))
            tickers = [
                {
                    "ticker": row[0],
                    "days": row[1],
                    "from": row[2].isoformat() if row[2] else None,
                    "to": row[3].isoformat() if row[3] else None,
                }
                for row in result
            ]
        return {"tickers": tickers, "count": len(tickers)}
    except Exception as exc:
        return {"error": str(exc), "tickers": []}


async def query_db(sql: str) -> dict:
    """
    Execute a read-only SQL SELECT query. Returns at most 100 rows.

    Security policy (enforced by _check_query_guardrails):
    - SELECT only — any other statement is rejected
    - Blocked keywords: DROP, TRUNCATE, DELETE, UPDATE, INSERT, CREATE,
      ALTER, GRANT, REVOKE, EXECUTE, COPY, PG_SLEEP, PG_READ_FILE, etc.
    - Table whitelist: only QUERYABLE_TABLES may be referenced in
      FROM / JOIN clauses; internal tables (agent_runs, approval_requests,
      prompt_versions, …) are blocked
    """
    error = _check_query_guardrails(sql)
    if error:
        return {
            "error": error,
            "rows": [],
            "scope": "blocked",
            "policy": "query_db_guardrail_v1",
        }

    # Extract tables for scope annotation
    referenced_tables = sorted(
        {m.group(1).lower() for m in _FROM_RE.finditer(sql)}
    )

    try:
        async with AsyncSessionLocal() as session:
            result = await session.execute(text(sql))
            rows = result.mappings().all()
            serialised = [_ser(dict(row)) for row in rows]
            truncated = len(serialised) > 100
            return {
                "rows": serialised[:100],
                "count": len(serialised[:100]),
                "total": len(serialised),
                "truncated": truncated,
                "scope": f"read:{','.join(referenced_tables)}",
                "policy": "query_db_guardrail_v1",
            }
    except Exception as exc:
        return {"error": str(exc), "rows": [], "scope": "error"}


# ---------------------------------------------------------------------------
# Analysis tools
# ---------------------------------------------------------------------------

async def get_price_stats(ticker: str, days: int = 30) -> dict:
    """Statistical summary for a ticker over the last N trading days."""
    symbol = ticker.strip().upper()
    days = max(1, min(days, 365))

    sql = (
        "SELECT date, close, returns, pnl FROM demo_prices "
        "WHERE ticker = :ticker ORDER BY date DESC LIMIT :days"
    )
    try:
        async with AsyncSessionLocal() as session:
            result = await session.execute(
                text(sql), {"ticker": symbol, "days": days}
            )
            rows = [dict(r._mapping) for r in result]

        if not rows:
            return {"ticker": symbol, "days": days, "error": "No data found"}

        rows = list(reversed(rows))  # chronological order
        closes = [r["close"] for r in rows if r["close"] is not None]
        returns = [r["returns"] for r in rows if r["returns"] is not None]

        avg_return = sum(returns) / len(returns) if returns else 0.0
        volatility = _std(returns)
        start_price = closes[0] if closes else None
        end_price = closes[-1] if closes else None
        price_change_pct = (
            (end_price - start_price) / start_price
            if start_price and start_price != 0
            else 0.0
        )
        max_dd = _max_drawdown(closes)

        return {
            "ticker": symbol,
            "days_analyzed": len(rows),
            "avg_return": round(avg_return, 6),
            "volatility": round(volatility, 6),
            "max_drawdown": round(max_dd, 6),
            "total_pnl": round(rows[-1]["pnl"] if rows else 0.0, 2),
            "start_price": round(start_price, 4) if start_price else None,
            "end_price": round(end_price, 4) if end_price else None,
            "price_change_pct": round(price_change_pct, 6),
            "rows": [_ser(row) for row in rows],
        }
    except Exception as exc:
        return {"error": str(exc), "ticker": symbol}


async def check_data_freshness(table_name: str) -> dict:
    """Check data freshness for a table (latest date, days since update)."""
    try:
        tbl = _safe_table(table_name)
    except ValueError as e:
        return {"error": str(e)}

    date_col, stale_days = _FRESHNESS_CONFIG.get(tbl, ("created_at", 7))

    try:
        async with AsyncSessionLocal() as session:
            count_result = await session.execute(
                text(f"SELECT COUNT(*) FROM {tbl}")
            )
            total_rows = count_result.scalar()

            latest_result = await session.execute(
                text(f"SELECT MAX({date_col}) FROM {tbl}")
            )
            latest_raw = latest_result.scalar()

        if latest_raw is None:
            return {
                "table": tbl,
                "total_rows": total_rows,
                "latest_date": None,
                "days_since_update": None,
                "status": "empty",
            }

        latest_date = (
            latest_raw.date()
            if isinstance(latest_raw, datetime)
            else latest_raw
        )
        today = datetime.now(UTC).date()
        days_since = (today - latest_date).days
        status = "fresh" if days_since <= stale_days else "stale"

        return {
            "table": tbl,
            "total_rows": total_rows,
            "latest_date": latest_date.isoformat(),
            "days_since_update": days_since,
            "stale_threshold_days": stale_days,
            "status": status,
        }
    except Exception as exc:
        return {"error": str(exc), "table": table_name}


async def get_missing_dates(
    ticker: str, start_date: str, end_date: str
) -> dict:
    """Find missing trading weekdays for a ticker in a date range."""
    symbol = ticker.strip().upper()
    try:
        start = date.fromisoformat(start_date)
        end = date.fromisoformat(end_date)
    except ValueError:
        return {"error": "Invalid date format. Use YYYY-MM-DD"}

    if start > end:
        return {"error": "start_date must be <= end_date"}

    all_weekdays: set[str] = set()
    cur = start
    while cur <= end:
        if cur.weekday() < 5:
            all_weekdays.add(cur.isoformat())
        cur += timedelta(days=1)

    sql = (
        "SELECT date FROM demo_prices "
        "WHERE ticker = :ticker AND date >= :start AND date <= :end "
        "ORDER BY date"
    )
    try:
        async with AsyncSessionLocal() as session:
            result = await session.execute(
                text(sql), {"ticker": symbol, "start": start, "end": end}
            )
            existing = {row[0].isoformat() for row in result}

        missing = sorted(all_weekdays - existing)
        total_weekdays = len(all_weekdays)
        coverage_pct = (
            round((len(existing) / total_weekdays) * 100, 2)
            if total_weekdays > 0
            else 0.0
        )

        return {
            "ticker": symbol,
            "start_date": start_date,
            "end_date": end_date,
            "total_weekdays": total_weekdays,
            "existing_records": len(existing),
            "missing_count": len(missing),
            "missing_dates": missing,
            "coverage_pct": coverage_pct,
        }
    except Exception as exc:
        return {"error": str(exc), "ticker": symbol}


async def detect_price_anomalies(
    ticker: str, days: int = 90, z_threshold: float = 2.0
) -> dict:
    """Detect return outliers exceeding z_threshold standard deviations."""
    symbol = ticker.strip().upper()
    days = max(1, min(days, 365))

    sql = (
        "SELECT date, close, returns FROM demo_prices "
        "WHERE ticker = :ticker ORDER BY date DESC LIMIT :days"
    )
    try:
        async with AsyncSessionLocal() as session:
            result = await session.execute(
                text(sql), {"ticker": symbol, "days": days}
            )
            rows = [dict(r._mapping) for r in result]

        if not rows:
            return {"ticker": symbol, "error": "No data found"}

        returns = [r["returns"] for r in rows if r["returns"] is not None]
        if len(returns) < 2:
            return {
                "ticker": symbol,
                "error": "Insufficient data for anomaly detection",
            }

        mean_r = sum(returns) / len(returns)
        std_r = _std(returns)

        anomalies: list[dict[str, Any]] = []
        for row in rows:
            r = row["returns"]
            if r is None or std_r == 0:
                continue
            z = (r - mean_r) / std_r
            if abs(z) > z_threshold:
                anomalies.append({
                    "date": _iso(row["date"]),
                    "close": (
                        round(row["close"], 4)
                        if row["close"] is not None
                        else None
                    ),
                    "return": round(r, 6),
                    "z_score": round(z, 4),
                })

        anomalies.sort(key=lambda x: x["date"])

        return {
            "ticker": symbol,
            "days_analyzed": len(rows),
            "mean_return": round(mean_r, 6),
            "std_return": round(std_r, 6),
            "z_threshold": z_threshold,
            "anomaly_count": len(anomalies),
            "anomalies": anomalies,
        }
    except Exception as exc:
        return {"error": str(exc), "ticker": symbol}


async def compare_tickers(tickers: list[str], days: int = 30) -> dict:
    """Compare tickers: correlation matrix and per-ticker stats. Max 5."""
    if not tickers:
        return {"error": "tickers list is empty"}
    symbols = [t.strip().upper() for t in tickers[:5]]
    days = max(1, min(days, 365))

    sql = (
        "SELECT date, ticker, close, returns FROM demo_prices "
        "WHERE ticker = ANY(:tickers) ORDER BY date DESC LIMIT :limit"
    )
    try:
        async with AsyncSessionLocal() as session:
            result = await session.execute(
                text(sql),
                {"tickers": symbols, "limit": days * len(symbols)},
            )
            all_rows = [dict(r._mapping) for r in result]

        ticker_returns: dict[str, list[float]] = {s: [] for s in symbols}
        ticker_closes: dict[str, list[float]] = {s: [] for s in symbols}
        ticker_dates: dict[str, list[str]] = {s: [] for s in symbols}

        for row in all_rows:
            sym = row["ticker"]
            if sym in ticker_returns:
                if row["returns"] is not None:
                    ticker_returns[sym].append(row["returns"])
                if row["close"] is not None:
                    ticker_closes[sym].append(row["close"])
                ticker_dates[sym].append(_iso(row["date"]))

        stats: dict[str, Any] = {}
        for sym in symbols:
            rets = ticker_returns[sym]
            closes = ticker_closes[sym]
            if not rets:
                stats[sym] = {"error": "No data"}
                continue
            stats[sym] = {
                "days": len(rets),
                "avg_return": round(sum(rets) / len(rets), 6),
                "volatility": round(_std(rets), 6),
                "max_drawdown": round(_max_drawdown(closes), 6),
                "date_range": {
                    "from": (
                        ticker_dates[sym][-1] if ticker_dates[sym] else None
                    ),
                    "to": (
                        ticker_dates[sym][0] if ticker_dates[sym] else None
                    ),
                },
            }

        corr_matrix: dict[str, dict[str, float | None]] = {}
        for s1 in symbols:
            corr_matrix[s1] = {}
            for s2 in symbols:
                if s1 == s2:
                    corr_matrix[s1][s2] = 1.0
                    continue
                xs = ticker_returns[s1]
                ys = ticker_returns[s2]
                min_len = min(len(xs), len(ys))
                corr_matrix[s1][s2] = _pearson(xs[:min_len], ys[:min_len])

        return {
            "tickers": symbols,
            "days_requested": days,
            "stats": stats,
            "correlation_matrix": corr_matrix,
        }
    except Exception as exc:
        return {"error": str(exc), "tickers": symbols}


# ---------------------------------------------------------------------------
# Write tools (always raise WriteToolError → ApprovalRequest)
# ---------------------------------------------------------------------------

async def insert_price_data(
    ticker: str,
    date: str,
    close: float,
    returns: float = 0.0,
    pnl: float = 0.0,
) -> dict:
    """Insert a price record into demo_prices. REQUIRES HUMAN APPROVAL."""
    raise WriteToolError(
        "write_db",
        {
            "operation": "insert",
            "table": "demo_prices",
            "ticker": ticker.strip().upper(),
            "date": date,
            "close": close,
            "returns": returns,
            "pnl": pnl,
        },
    )


async def delete_prices(
    ticker: str, before_date: str | None = None
) -> dict:
    """Delete price records for a ticker. REQUIRES HUMAN APPROVAL."""
    raise WriteToolError(
        "write_db",
        {
            "operation": "delete",
            "table": "demo_prices",
            "ticker": ticker.strip().upper(),
            "before_date": before_date,
        },
    )


async def update_price_data(
    ticker: str,
    date: str,
    close: float | None = None,
    returns: float | None = None,
    pnl: float | None = None,
) -> dict:
    """Update a price record in demo_prices. REQUIRES HUMAN APPROVAL."""
    if close is None and returns is None and pnl is None:
        return {
            "error": "At least one of close, returns, pnl must be provided"
        }
    updates: dict = {}
    if close is not None:
        updates["close"] = close
    if returns is not None:
        updates["returns"] = returns
    if pnl is not None:
        updates["pnl"] = pnl
    raise WriteToolError(
        "write_db",
        {
            "operation": "update",
            "table": "demo_prices",
            "ticker": ticker.strip().upper(),
            "date": date,
            "updates": updates,
        },
    )


async def backfill_market_data(ticker: str, days: int = 30) -> dict:
    """
    Fetch daily data from Yahoo Finance and write it into demo_prices.
    REQUIRES HUMAN APPROVAL before the rows are inserted.
    """
    from app.tools.mcp_client import fetch_market_data

    symbol = ticker.strip().upper()
    days = max(1, min(days, 365))

    result = await fetch_market_data(symbol, days)
    if result.get("error"):
        return {
            "error": result["error"],
            "ticker": symbol,
            "rows_fetched": 0,
        }

    rows = result.get("rows", [])
    if not rows:
        return {
            "error": "Yahoo Finance returned no rows",
            "ticker": symbol,
            "rows_fetched": 0,
        }

    # Normalise: ensure ticker field is present in every row
    for row in rows:
        row.setdefault("ticker", symbol)

    raise WriteToolError(
        "write_db",
        {
            "operation": "backfill",
            "table": "demo_prices",
            "ticker": symbol,
            "rows": rows,
            "count": len(rows),
        },
    )
