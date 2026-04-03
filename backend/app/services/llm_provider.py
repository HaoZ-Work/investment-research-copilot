"""
LLM provider registry — reuses the ProviderConfig logic from claude-chat-python.
Reads providers.local.json, exposes the active provider, and wraps litellm.completion.
"""

import json
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from app.core.config import settings

# Tool definitions in OpenAI format (litellm normalises to each provider's native format)
TOOLS: list[dict] = [
    {
        "type": "function",
        "function": {
            "name": "retrieve_docs",
            "description": "Retrieve relevant SOPs, research procedures, or documentation from the knowledge base.",
            "parameters": {
                "type": "object",
                "properties": {"query": {"type": "string", "description": "Search query"}},
                "required": ["query"],
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "query_db",
            "description": "Execute a read-only SQL SELECT query against the demo_prices table. Columns: date, ticker, close, returns, pnl.",
            "parameters": {
                "type": "object",
                "properties": {"sql": {"type": "string", "description": "SQL SELECT statement"}},
                "required": ["sql"],
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "fetch_market_data",
            "description": "Fetch recent daily market data from Yahoo Finance for a ticker when local database rows are missing. Returns date, ticker, close, returns, pnl, and source metadata.",
            "parameters": {
                "type": "object",
                "properties": {
                    "ticker": {"type": "string", "description": "Ticker symbol, e.g. NVDA"},
                    "days": {
                        "type": "integer",
                        "description": "Number of recent trading days to return",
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
            "description": "Check GitHub repository CI/CD status and open pull requests.",
            "parameters": {
                "type": "object",
                "properties": {"repo": {"type": "string", "description": "owner/repo format, e.g. HaoZ-Work/memex"}},
                "required": ["repo"],
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "check_k8s_status",
            "description": "Check Kubernetes workload health and pod status for a given namespace.",
            "parameters": {
                "type": "object",
                "properties": {"namespace": {"type": "string", "description": "Kubernetes namespace"}},
                "required": ["namespace"],
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "write_code",
            "description": "Write or update a code file. REQUIRES HUMAN APPROVAL before execution.",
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
            "description": "Create a GitHub pull request. REQUIRES HUMAN APPROVAL before execution.",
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
            "description": "Trigger an Argo CD application sync / deployment. REQUIRES HUMAN APPROVAL before execution.",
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
    def litellm_model(self) -> str:
        prefix = {
            "anthropic-messages": "anthropic",
            "openai-chat": "openai",
            "openai-responses": "openai",
            "google-generative-ai": "gemini",
        }.get(self.api)
        if not prefix:
            raise RuntimeError(f"Unsupported provider api type: {self.api}")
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


def set_active(name: str) -> ProviderConfig:
    global _active_name
    _ensure_loaded()
    if name not in _registry:
        available = list(_registry.keys())
        raise ValueError(f"Unknown provider '{name}'. Available: {available}")
    _active_name = name
    return _registry[_active_name]


def call_llm(messages: list[dict], system_prompt: str, max_tokens: int = 4096) -> Any:
    """Call the active provider via litellm. Returns the litellm response object."""
    from litellm import completion

    provider = get_active()
    full_messages = [{"role": "system", "content": system_prompt}, *messages]

    return completion(
        model=provider.litellm_model,
        api_key=provider.api_key,
        api_base=provider.base_url,
        max_tokens=max_tokens,
        messages=full_messages,
        tools=TOOLS,
        tool_choice="auto",
    )
