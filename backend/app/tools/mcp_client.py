"""
MCP/tool execution layer for V1.
Read-only tools execute immediately; write tools raise WriteToolError and flow into human approval.
"""

from typing import Any

import httpx

from app.core.config import settings
from app.knowledge.retrieval import retrieve_knowledge
from app.services.catalog_service import get_dataset_catalog_profile
from app.tools.db_tool import (
    backfill_market_data,
    check_data_freshness,
    compare_tickers,
    delete_prices,
    describe_table,
    detect_price_anomalies,
    get_missing_dates,
    get_price_stats,
    insert_price_data,
    list_tables,
    list_tickers,
    query_db,
    update_price_data,
)
from app.tools.k8s_tool import check_copilot_k8s_status
from app.tools.write_tool_error import WriteToolError

# Re-export so existing imports keep working
__all__ = [
    "REQUIRES_APPROVAL",
    "TOOL_REGISTRY",
    "WriteToolError",
    "call_tool",
    "check_data_freshness",
    "check_copilot_k8s_status",
    "check_github_status",
    "check_k8s_status",
    "compare_tickers",
    "create_pr",
    "backfill_market_data",
    "delete_prices",
    "describe_table",
    "detect_price_anomalies",
    "fetch_market_data",
    "get_dataset_catalog",
    "get_missing_dates",
    "get_price_stats",
    "insert_price_data",
    "list_tables",
    "list_tickers",
    "query_db",
    "retrieve_docs",
    "trigger_deploy",
    "write_code",
]

REQUIRES_APPROVAL: set[str] = {
    "write_code",
    "create_pr",
    "trigger_deploy",
    "write_db",
    "modify_pipeline",
}


async def retrieve_docs(
    query: str,
    role_profile: str | None = None,
    knowledge_scope: str | None = None,
    top_k: int = 5,
) -> dict:
    """Tool-facing wrapper over the Knowledge Layer retrieval contract."""
    return await retrieve_knowledge(
        query=query,
        role_profile=role_profile,
        knowledge_scope=knowledge_scope,
        top_k=top_k,
    )


async def fetch_market_data(ticker: str, days: int = 30) -> dict:
    """Fetch daily market data from Yahoo Finance when local DB has no rows."""
    from datetime import UTC, datetime

    symbol = ticker.strip().upper()
    if not symbol:
        return {"error": "ticker is required", "rows": [], "count": 0}

    def _range(d: int) -> str:
        if d <= 5: return "5d"
        if d <= 30: return "1mo"
        if d <= 90: return "3mo"
        if d <= 180: return "6mo"
        if d <= 365: return "1y"
        if d <= 730: return "2y"
        return "5y"

    url = f"https://query1.finance.yahoo.com/v8/finance/chart/{symbol}"
    params = {"range": _range(days), "interval": "1d", "includeAdjustedClose": "true"}
    headers = {"User-Agent": "Mozilla/5.0"}

    try:
        async with httpx.AsyncClient(timeout=20, headers=headers, follow_redirects=True) as client:
            resp = await client.get(url, params=params)
            resp.raise_for_status()
            payload = resp.json()
    except Exception as exc:
        return {"ticker": symbol, "source": "yahoo_finance", "error": str(exc), "rows": [], "count": 0}

    chart = payload.get("chart", {})
    results = chart.get("result") or []
    if chart.get("error") or not results:
        return {
            "ticker": symbol, "source": "yahoo_finance",
            "error": chart.get("error") or "No market data returned",
            "rows": [], "count": 0,
        }

    result = results[0]
    timestamps = result.get("timestamp") or []
    quote = ((result.get("indicators") or {}).get("quote") or [{}])[0]
    closes = quote.get("close") or []
    meta = result.get("meta") or {}

    rows: list[dict[str, Any]] = []
    previous_close = None
    cumulative_pnl = 0.0
    for ts, close_price in zip(timestamps, closes):
        if close_price is None:
            continue
        trading_date = datetime.fromtimestamp(ts, tz=UTC).date().isoformat()
        daily_return = 0.0 if previous_close is None else (close_price / previous_close) - 1
        pnl_delta = 0.0 if previous_close is None else (close_price - previous_close) * 100
        cumulative_pnl += pnl_delta
        rows.append({
            "date": trading_date,
            "ticker": symbol,
            "close": round(close_price, 4),
            "returns": round(daily_return, 6),
            "pnl": round(cumulative_pnl, 2),
        })
        previous_close = close_price

    sliced = rows[-days:] if days > 0 else rows
    return {
        "ticker": symbol, "source": "yahoo_finance",
        "currency": meta.get("currency", "USD"),
        "rows": sliced, "count": len(sliced),
    }


async def get_dataset_catalog(table_name: str) -> dict:
    """Return business metadata, schema descriptions, and data quality profile."""
    try:
        profile = await get_dataset_catalog_profile(table_name=table_name)
    except ValueError as exc:
        return {"table_name": table_name, "error": str(exc)}
    if profile is None:
        return {
            "table_name": table_name,
            "error": f"Dataset metadata not found for table: {table_name}",
        }
    return profile.model_dump()


async def check_github_status(repo: str) -> dict:
    """Fetch recent workflow runs and open PRs for a GitHub repo."""
    if not settings.github_token:
        return {
            "repo": repo, "status": "mock", "open_prs": 2,
            "latest_run": {"name": "CI", "conclusion": "success", "status": "completed"},
        }
    headers = {
        "Authorization": f"Bearer {settings.github_token}",
        "Accept": "application/vnd.github+json",
    }
    async with httpx.AsyncClient(timeout=10, headers=headers) as client:
        try:
            prs_resp = await client.get(f"https://api.github.com/repos/{repo}/pulls?state=open&per_page=5")
            runs_resp = await client.get(f"https://api.github.com/repos/{repo}/actions/runs?per_page=1")
            prs = prs_resp.json() if prs_resp.status_code == 200 else []
            runs = runs_resp.json().get("workflow_runs", []) if runs_resp.status_code == 200 else []
            latest = runs[0] if runs else {}
            return {
                "repo": repo, "open_prs": len(prs),
                "latest_run": {
                    "name": latest.get("name"),
                    "status": latest.get("status"),
                    "conclusion": latest.get("conclusion"),
                },
            }
        except Exception as exc:
            return {"repo": repo, "error": str(exc)}


async def check_k8s_status(namespace: str) -> dict:
    """Check Kubernetes workload health via Memex MCP."""
    if not settings.memex_mcp_url:
        return {
            "namespace": namespace, "status": "mock",
            "pods": [
                {"name": "backend-abc12", "phase": "Running", "ready": True},
                {"name": "frontend-def34", "phase": "Running", "ready": True},
            ],
        }
    try:
        async with httpx.AsyncClient(timeout=10) as client:
            resp = await client.post(
                f"{settings.memex_mcp_url}/tools/k8s_resource_get",
                json={"namespace": namespace, "kind": "Pod"},
            )
            resp.raise_for_status()
            return resp.json()
    except Exception as exc:
        return {"namespace": namespace, "error": str(exc)}


async def write_code(file_path: str, content: str) -> dict:
    """Write code to a file — requires approval."""
    raise WriteToolError("write_code", {"file_path": file_path, "content": content})


async def create_pr(title: str, body: str, branch: str) -> dict:
    """Create a pull request — requires approval."""
    raise WriteToolError("create_pr", {"title": title, "body": body, "branch": branch})


async def trigger_deploy(app_name: str, revision: str) -> dict:
    """Trigger an Argo CD sync / deploy — requires approval."""
    raise WriteToolError("trigger_deploy", {"app_name": app_name, "revision": revision})


TOOL_REGISTRY: dict[str, Any] = {
    # DB — exploration
    "list_tables": list_tables,
    "describe_table": describe_table,
    "list_tickers": list_tickers,
    "get_dataset_catalog": get_dataset_catalog,
    "query_db": query_db,
    # DB — analysis
    "get_price_stats": get_price_stats,
    "check_data_freshness": check_data_freshness,
    "get_missing_dates": get_missing_dates,
    "detect_price_anomalies": detect_price_anomalies,
    "compare_tickers": compare_tickers,
    # DB — write (require approval)
    "insert_price_data": insert_price_data,
    "update_price_data": update_price_data,
    "delete_prices": delete_prices,
    "backfill_market_data": backfill_market_data,
    # External / platform
    "retrieve_docs": retrieve_docs,
    "fetch_market_data": fetch_market_data,
    "check_github_status": check_github_status,
    "check_copilot_k8s_status": check_copilot_k8s_status,
    "check_k8s_status": check_k8s_status,
    "write_code": write_code,
    "create_pr": create_pr,
    "trigger_deploy": trigger_deploy,
}


async def call_tool(tool_name: str, tool_input: dict) -> dict:
    """Dispatch one tool call through the shared Tool Policy."""
    fn = TOOL_REGISTRY.get(tool_name)
    if fn is None:
        return {"error": f"Unknown tool: {tool_name}"}
    return await fn(**tool_input)
