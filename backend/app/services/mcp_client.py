"""
MCP/tool client for V1.
Each function corresponds to one agent-callable tool.
Read-only tools execute immediately; write tools raise WriteToolError to trigger approval flow.
"""

from datetime import UTC, datetime
from typing import Any

import httpx

from app.core.config import settings

# Tools that require human approval before execution
REQUIRES_APPROVAL: set[str] = {
    "write_code",
    "create_pr",
    "trigger_deploy",
    "write_db",
    "modify_pipeline",
}


class WriteToolError(Exception):
    """Raised when a write tool is called — signals that an approval request should be created."""
    def __init__(self, action_type: str, payload: dict):
        self.action_type = action_type
        self.payload = payload
        super().__init__(f"Approval required for: {action_type}")


async def retrieve_docs(query: str) -> dict:
    """Retrieve SOPs / documents from Memex MCP."""
    if not settings.memex_mcp_url:
        return {"content": f"[Memex not configured] Would search for: {query}", "source": "mock"}
    try:
        async with httpx.AsyncClient(timeout=10) as client:
            resp = await client.post(
                f"{settings.memex_mcp_url}/tools/retrieve_docs",
                json={"query": query},
            )
            resp.raise_for_status()
            return resp.json()
    except Exception as exc:
        return {"content": f"[Doc retrieval error: {exc}]", "source": "error"}


async def query_db(sql: str) -> dict:
    """Execute a read-only SQL query against the demo_prices table via internal API."""
    # Whitelist: only SELECT allowed
    stripped = sql.strip().upper()
    if not stripped.startswith("SELECT"):
        raise WriteToolError("write_db", {"sql": sql})

    from app.db.database import AsyncSessionLocal
    from sqlalchemy import text

    try:
        async with AsyncSessionLocal() as session:
            result = await session.execute(text(sql))
            rows = result.mappings().all()
            return {"rows": [dict(r) for r in rows], "count": len(rows)}
    except Exception as exc:
        return {"error": str(exc), "rows": []}


def _market_data_range(days: int) -> str:
    if days <= 5:
        return "5d"
    if days <= 30:
        return "1mo"
    if days <= 90:
        return "3mo"
    if days <= 180:
        return "6mo"
    if days <= 365:
        return "1y"
    if days <= 730:
        return "2y"
    return "5y"


async def fetch_market_data(ticker: str, days: int = 30) -> dict:
    """Fetch daily market data from Yahoo Finance when local DB has no rows."""
    symbol = ticker.strip().upper()
    if not symbol:
        return {"error": "ticker is required", "rows": [], "count": 0}

    url = f"https://query1.finance.yahoo.com/v8/finance/chart/{symbol}"
    params = {
        "range": _market_data_range(days),
        "interval": "1d",
        "includeAdjustedClose": "true",
    }
    headers = {"User-Agent": "Mozilla/5.0"}

    try:
        async with httpx.AsyncClient(timeout=20, headers=headers, follow_redirects=True) as client:
            resp = await client.get(url, params=params)
            resp.raise_for_status()
            payload = resp.json()
    except Exception as exc:
        return {
            "ticker": symbol,
            "source": "yahoo_finance",
            "error": str(exc),
            "rows": [],
            "count": 0,
        }

    chart = payload.get("chart", {})
    results = chart.get("result") or []
    if chart.get("error") or not results:
        return {
            "ticker": symbol,
            "source": "yahoo_finance",
            "error": chart.get("error") or "No market data returned",
            "rows": [],
            "count": 0,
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

    sliced_rows = rows[-days:] if days > 0 else rows
    return {
        "ticker": symbol,
        "source": "yahoo_finance",
        "currency": meta.get("currency", "USD"),
        "rows": sliced_rows,
        "count": len(sliced_rows),
    }


async def check_github_status(repo: str) -> dict:
    """Fetch recent workflow runs and open PRs for a GitHub repo."""
    if not settings.github_token:
        return {
            "repo": repo,
            "status": "mock",
            "open_prs": 2,
            "latest_run": {"name": "CI", "conclusion": "success", "status": "completed"},
        }
    headers = {"Authorization": f"Bearer {settings.github_token}", "Accept": "application/vnd.github+json"}
    async with httpx.AsyncClient(timeout=10, headers=headers) as client:
        try:
            prs_resp = await client.get(f"https://api.github.com/repos/{repo}/pulls?state=open&per_page=5")
            runs_resp = await client.get(f"https://api.github.com/repos/{repo}/actions/runs?per_page=1")
            prs = prs_resp.json() if prs_resp.status_code == 200 else []
            runs = runs_resp.json().get("workflow_runs", []) if runs_resp.status_code == 200 else []
            latest = runs[0] if runs else {}
            return {
                "repo": repo,
                "open_prs": len(prs),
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
            "namespace": namespace,
            "status": "mock",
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


# Tool registry: maps tool_name -> coroutine function
TOOL_REGISTRY: dict[str, Any] = {
    "retrieve_docs": retrieve_docs,
    "query_db": query_db,
    "fetch_market_data": fetch_market_data,
    "check_github_status": check_github_status,
    "check_k8s_status": check_k8s_status,
    "write_code": write_code,
    "create_pr": create_pr,
    "trigger_deploy": trigger_deploy,
}


async def call_tool(tool_name: str, tool_input: dict) -> dict:
    """Dispatch a tool call. Raises WriteToolError for write operations."""
    fn = TOOL_REGISTRY.get(tool_name)
    if fn is None:
        return {"error": f"Unknown tool: {tool_name}"}
    return await fn(**tool_input)
