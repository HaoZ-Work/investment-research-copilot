"""
LLM provider registry — reuses the ProviderConfig logic from
claude-chat-python. Reads providers.local.json, exposes the active
provider, and wraps litellm.completion.
"""

import json
from dataclasses import dataclass
from pathlib import Path
from types import SimpleNamespace
from typing import Any

from app.core.config import settings

# Tool definitions in OpenAI format
# (litellm normalises to each provider's native format)
TOOLS: list[dict] = [
    {
        "type": "function",
        "function": {
            "name": "retrieve_docs",
            "description": (
                "Retrieve relevant SOPs, research docs, schema notes, "
                "or runbooks from the built-in knowledge base."
            ),
            "parameters": {
                "type": "object",
                "properties": {
                    "query": {
                        "type": "string",
                        "description": "Search query",
                    },
                    "knowledge_scope": {
                        "type": "string",
                        "description": (
                            "Optional knowledge scope, e.g. "
                            "research_methodology or data_quality_runbook"
                        ),
                    },
                    "top_k": {
                        "type": "integer",
                        "description": (
                            "Maximum number of document chunks to retrieve"
                        ),
                        "default": 5,
                    },
                },
                "required": ["query"],
            },
        },
    },
    # --- DB: exploration ---
    {
        "type": "function",
        "function": {
            "name": "list_tables",
            "description": "List all tables in the database.",
            "parameters": {
                "type": "object",
                "properties": {},
                "required": [],
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "describe_table",
            "description": (
                "Describe a database table: column names, types, "
                "row count, and up to 3 sample rows."
            ),
            "parameters": {
                "type": "object",
                "properties": {
                    "table_name": {
                        "type": "string",
                        "description": (
                            "Table name (alphanumeric and underscores only)"
                        ),
                    },
                },
                "required": ["table_name"],
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "get_dataset_catalog",
            "description": (
                "Retrieve business metadata, field descriptions, freshness, "
                "ticker coverage, and sample rows for a dataset table from "
                "the shared Dataset Catalog semantic layer."
            ),
            "parameters": {
                "type": "object",
                "properties": {
                    "table_name": {
                        "type": "string",
                        "description": "Dataset table name, e.g. demo_prices",
                    },
                },
                "required": ["table_name"],
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "list_tickers",
            "description": (
                "List all stock tickers available in the demo_prices "
                "table with their date ranges and record counts."
            ),
            "parameters": {
                "type": "object",
                "properties": {},
                "required": [],
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "query_db",
            "description": (
                "Execute a read-only SQL SELECT query. Returns at most "
                "100 rows. Available tables: demo_prices (date, ticker, "
                "close, returns, pnl), tasks, agent_runs, tool_calls, "
                "approval_requests, prompt_templates, prompt_versions."
            ),
            "parameters": {
                "type": "object",
                "properties": {
                    "sql": {
                        "type": "string",
                        "description": "SQL SELECT statement",
                    },
                },
                "required": ["sql"],
            },
        },
    },
    # --- DB: analysis ---
    {
        "type": "function",
        "function": {
            "name": "get_price_stats",
            "description": (
                "Statistical summary for a stock ticker over the last N "
                "trading days: avg return, volatility, max drawdown, "
                "total PnL, price change %."
            ),
            "parameters": {
                "type": "object",
                "properties": {
                    "ticker": {
                        "type": "string",
                        "description": "Stock ticker symbol, e.g. MSFT",
                    },
                    "days": {
                        "type": "integer",
                        "description": (
                            "Number of recent trading days to analyse "
                            "(default 30, max 365)"
                        ),
                    },
                },
                "required": ["ticker"],
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "check_data_freshness",
            "description": (
                "Check how up-to-date a table's data is: latest record "
                "date, days since last update, fresh/stale status. "
                "Use for data pipeline monitoring."
            ),
            "parameters": {
                "type": "object",
                "properties": {
                    "table_name": {
                        "type": "string",
                        "description": "Table name to check, e.g. demo_prices",
                    },
                },
                "required": ["table_name"],
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "get_missing_dates",
            "description": (
                "Detect missing trading days (weekday gaps) for a ticker "
                "in a date range. Returns missing dates list and coverage "
                "percentage. Use before data backfill operations."
            ),
            "parameters": {
                "type": "object",
                "properties": {
                    "ticker": {
                        "type": "string",
                        "description": "Stock ticker symbol",
                    },
                    "start_date": {
                        "type": "string",
                        "description": "Start date in ISO format YYYY-MM-DD",
                    },
                    "end_date": {
                        "type": "string",
                        "description": "End date in ISO format YYYY-MM-DD",
                    },
                },
                "required": ["ticker", "start_date", "end_date"],
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "detect_price_anomalies",
            "description": (
                "Find days where the daily return deviates more than "
                "z_threshold standard deviations from the mean. "
                "Use for data quality checks."
            ),
            "parameters": {
                "type": "object",
                "properties": {
                    "ticker": {
                        "type": "string",
                        "description": "Stock ticker symbol",
                    },
                    "days": {
                        "type": "integer",
                        "description": (
                            "Number of recent trading days to analyse "
                            "(default 90)"
                        ),
                    },
                    "z_threshold": {
                        "type": "number",
                        "description": (
                            "Z-score threshold for anomaly detection "
                            "(default 2.0)"
                        ),
                    },
                },
                "required": ["ticker"],
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "compare_tickers",
            "description": (
                "Compare up to 5 tickers: returns a Pearson correlation "
                "matrix and per-ticker stats (avg return, volatility, "
                "max drawdown)."
            ),
            "parameters": {
                "type": "object",
                "properties": {
                    "tickers": {
                        "type": "array",
                        "items": {"type": "string"},
                        "description": (
                            "List of ticker symbols to compare (max 5)"
                        ),
                    },
                    "days": {
                        "type": "integer",
                        "description": (
                            "Number of recent trading days (default 30)"
                        ),
                    },
                },
                "required": ["tickers"],
            },
        },
    },
    # --- DB: write (require human approval) ---
    {
        "type": "function",
        "function": {
            "name": "backfill_market_data",
            "description": (
                "Fetch daily OHLC data from Yahoo Finance for a ticker "
                "and write it into demo_prices. Use this to persist "
                "market data that was fetched but not yet stored. "
                "REQUIRES HUMAN APPROVAL before rows are inserted."
            ),
            "parameters": {
                "type": "object",
                "properties": {
                    "ticker": {
                        "type": "string",
                        "description": "Ticker symbol, e.g. NVDA",
                    },
                    "days": {
                        "type": "integer",
                        "description": (
                            "Number of recent trading days to fetch "
                            "and insert (default 30, max 365)"
                        ),
                    },
                },
                "required": ["ticker"],
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "insert_price_data",
            "description": (
                "Insert a price record into demo_prices. "
                "REQUIRES HUMAN APPROVAL before execution."
            ),
            "parameters": {
                "type": "object",
                "properties": {
                    "ticker": {
                        "type": "string",
                        "description": "Stock ticker symbol",
                    },
                    "date": {
                        "type": "string",
                        "description": "Trading date in ISO format YYYY-MM-DD",
                    },
                    "close": {
                        "type": "number",
                        "description": "Closing price",
                    },
                    "returns": {
                        "type": "number",
                        "description": "Daily return (default 0.0)",
                    },
                    "pnl": {
                        "type": "number",
                        "description": "Cumulative PnL (default 0.0)",
                    },
                },
                "required": ["ticker", "date", "close"],
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "update_price_data",
            "description": (
                "Update an existing price record in demo_prices for a "
                "specific ticker and date. Use to correct anomalous values "
                "identified by detect_price_anomalies. "
                "REQUIRES HUMAN APPROVAL before execution."
            ),
            "parameters": {
                "type": "object",
                "properties": {
                    "ticker": {
                        "type": "string",
                        "description": "Stock ticker symbol",
                    },
                    "date": {
                        "type": "string",
                        "description": "Trading date in ISO format YYYY-MM-DD",
                    },
                    "close": {
                        "type": "number",
                        "description": "Corrected closing price",
                    },
                    "returns": {
                        "type": "number",
                        "description": "Corrected daily return",
                    },
                    "pnl": {
                        "type": "number",
                        "description": "Corrected cumulative PnL",
                    },
                },
                "required": ["ticker", "date"],
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "delete_prices",
            "description": (
                "Delete price records for a ticker from demo_prices, "
                "optionally only before a given date. "
                "REQUIRES HUMAN APPROVAL before execution."
            ),
            "parameters": {
                "type": "object",
                "properties": {
                    "ticker": {
                        "type": "string",
                        "description": "Stock ticker symbol",
                    },
                    "before_date": {
                        "type": "string",
                        "description": (
                            "Optional ISO date; delete only records "
                            "before this date"
                        ),
                    },
                },
                "required": ["ticker"],
            },
        },
    },
    # --- External / platform ---
    {
        "type": "function",
        "function": {
            "name": "fetch_market_data",
            "description": (
                "Fetch recent daily market data from Yahoo Finance for a "
                "ticker when local database rows are missing. Returns "
                "date, ticker, close, returns, pnl, and source metadata."
            ),
            "parameters": {
                "type": "object",
                "properties": {
                    "ticker": {
                        "type": "string",
                        "description": "Ticker symbol, e.g. NVDA",
                    },
                    "days": {
                        "type": "integer",
                        "description": "Number of recent trading days",
                        "default": 30,
                    },
                },
                "required": ["ticker"],
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "check_github_status",
            "description": (
                "Check GitHub repository CI/CD status and open pull "
                "requests."
            ),
            "parameters": {
                "type": "object",
                "properties": {
                    "repo": {
                        "type": "string",
                        "description": (
                            "owner/repo format, e.g. HaoZ-Work/memex"
                        ),
                    },
                },
                "required": ["repo"],
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "check_copilot_k8s_status",
            "description": (
                "Inspect only the local Investment Research Copilot "
                "deployment namespace in Kubernetes. Returns pod, service, "
                "PVC, warning event, backend /health, and overall status "
                "for the copilot app itself."
            ),
            "parameters": {
                "type": "object",
                "properties": {},
                "required": [],
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "check_k8s_status",
            "description": (
                "Check Kubernetes workload health and pod status for a "
                "given namespace."
            ),
            "parameters": {
                "type": "object",
                "properties": {
                    "namespace": {
                        "type": "string",
                        "description": "Kubernetes namespace",
                    },
                },
                "required": ["namespace"],
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "write_code",
            "description": (
                "Write or update a code file. "
                "REQUIRES HUMAN APPROVAL before execution."
            ),
            "parameters": {
                "type": "object",
                "properties": {
                    "file_path": {"type": "string"},
                    "content": {"type": "string"},
                },
                "required": ["file_path", "content"],
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "create_pr",
            "description": (
                "Create a GitHub pull request. "
                "REQUIRES HUMAN APPROVAL before execution."
            ),
            "parameters": {
                "type": "object",
                "properties": {
                    "title": {"type": "string"},
                    "body": {"type": "string"},
                    "branch": {"type": "string"},
                },
                "required": ["title", "body", "branch"],
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "trigger_deploy",
            "description": (
                "Trigger an Argo CD application sync / deployment. "
                "REQUIRES HUMAN APPROVAL before execution."
            ),
            "parameters": {
                "type": "object",
                "properties": {
                    "app_name": {"type": "string"},
                    "revision": {"type": "string"},
                },
                "required": ["app_name", "revision"],
            },
        },
    },
]


@dataclass
class ProviderConfig:
    name: str
    api: str
    base_url: str
    api_key: str
    model: str
    display_name: str

    @property
    def is_gemini(self) -> bool:
        return self.api == "google-generative-ai"

    @property
    def is_e2e_mock(self) -> bool:
        return self.api == "e2e-mock"

    @property
    def litellm_model(self) -> str:
        prefix = {
            "anthropic-messages": "anthropic",
            "openai-chat": "openai",
            "openai-responses": "openai",
            "google-generative-ai": "gemini",
        }.get(self.api)
        if not prefix:
            raise RuntimeError(
                f"Unsupported provider api type: {self.api}"
            )
        return f"{prefix}/{self.model}"


def _load_registry() -> dict[str, ProviderConfig]:
    path = Path(settings.llm_providers_file)
    if not path.exists():
        raise FileNotFoundError(f"providers file not found: {path}")

    payload = json.loads(path.read_text())
    providers_block = payload.get("models", payload).get("providers", {})

    result: dict[str, ProviderConfig] = {}
    for name, data in providers_block.items():
        models = data.get("models", [])
        if not models:
            continue
        m = models[0]
        result[name] = ProviderConfig(
            name=name,
            api=data["api"],
            base_url=data["baseUrl"],
            api_key=data["apiKey"],
            model=m["id"],
            display_name=m.get("name", m["id"]),
        )

    result["e2e-mock"] = ProviderConfig(
        name="e2e-mock",
        api="e2e-mock",
        base_url="mock://local",
        api_key="mock",
        model="deterministic-e2e",
        display_name="E2E Mock",
    )
    return result


# Module-level state (lives for the duration of the process)
_registry: dict[str, ProviderConfig] = {}
_active_name: str = ""


def _ensure_loaded() -> None:
    global _registry, _active_name
    if not _registry:
        _registry = _load_registry()
        _active_name = settings.llm_default_provider
        if _active_name not in _registry:
            _active_name = next(iter(_registry))


def list_providers() -> list[dict]:
    _ensure_loaded()
    return [
        {
            "name": p.name,
            "display_name": p.display_name,
            "model": p.model,
            "api": p.api,
            "active": p.name == _active_name,
        }
        for p in _registry.values()
    ]


def get_active() -> ProviderConfig:
    _ensure_loaded()
    return _registry[_active_name]


def get_provider(name: str) -> ProviderConfig:
    _ensure_loaded()
    if name not in _registry:
        available = list(_registry.keys())
        raise ValueError(
            f"Unknown provider '{name}'. Available: {available}"
        )
    return _registry[name]


def set_active(name: str) -> ProviderConfig:
    global _active_name
    _ensure_loaded()
    if name not in _registry:
        available = list(_registry.keys())
        raise ValueError(
            f"Unknown provider '{name}'. Available: {available}"
        )
    _active_name = name
    return _registry[_active_name]


def call_llm(
    messages: list[dict],
    system_prompt: str,
    max_tokens: int = 4096,
) -> Any:
    """Call the active provider via litellm."""
    provider = get_active()
    if provider.is_e2e_mock:
        return _call_e2e_mock(messages)

    from litellm import completion

    full_messages = [
        {"role": "system", "content": system_prompt},
        *messages,
    ]

    return completion(
        model=provider.litellm_model,
        api_key=provider.api_key,
        api_base=provider.base_url,
        max_tokens=max_tokens,
        messages=full_messages,
        tools=TOOLS,
        tool_choice="auto",
    )


def _call_e2e_mock(messages: list[dict]) -> Any:
    """Return deterministic responses for browser E2E tests."""
    has_tool_result = any(message.get("role") == "tool" for message in messages)
    combined_text = "\n".join(
        str(message.get("content") or "")
        for message in messages
    ).lower()

    if "human review is complete" in combined_text:
        return _mock_text_response(
            "## Final Summary\n\nApproved write operation completed. "
            "The requested market-data update was reviewed and applied, "
            "and the run can be closed safely."
        )

    if has_tool_result:
        return _mock_text_response(
            "## Final Summary\n\nE2E mock tool execution completed. "
            "The agent received a tool result, synthesized a deterministic "
            "summary, and persisted the run trace for UI verification."
        )

    if "approval e2e" in combined_text or "insert_price_data" in combined_text:
        return _mock_tool_response(
            tool_call_id="mock-insert-approval",
            tool_name="insert_price_data",
            arguments={
                "ticker": "MSFT",
                "date": "2026-04-04",
                "close": 412.34,
                "returns": 0.001,
                "pnl": 12.34,
            },
        )

    if "catalog e2e" in combined_text or "demo_prices" in combined_text:
        return _mock_tool_response(
            tool_call_id="mock-catalog-read",
            tool_name="get_dataset_catalog",
            arguments={"table_name": "demo_prices"},
        )

    return _mock_text_response(
        "## Final Summary\n\nE2E mock run completed successfully. "
        "The workspace, run preview, and task history are wired correctly "
        "under a deterministic test provider."
    )


def _mock_text_response(content: str) -> Any:
    return SimpleNamespace(
        choices=[
            SimpleNamespace(
                finish_reason="stop",
                message=SimpleNamespace(content=content, tool_calls=None),
            )
        ]
    )


def _mock_tool_response(
    tool_call_id: str,
    tool_name: str,
    arguments: dict[str, Any],
) -> Any:
    return SimpleNamespace(
        choices=[
            SimpleNamespace(
                finish_reason="tool_calls",
                message=SimpleNamespace(
                    content="",
                    tool_calls=[
                        SimpleNamespace(
                            id=tool_call_id,
                            function=SimpleNamespace(
                                name=tool_name,
                                arguments=json.dumps(arguments),
                            ),
                        )
                    ],
                ),
            )
        ]
    )
