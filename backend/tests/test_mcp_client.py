import pytest
from app.tools import mcp_client
from app.tools.mcp_client import (
    call_tool,
    WriteToolError,
    REQUIRES_APPROVAL,
    fetch_market_data,
    retrieve_docs,
    check_github_status,
    check_k8s_status,
)


@pytest.mark.asyncio
async def test_retrieve_docs_mock():
    """retrieve_docs returns a response even without Memex configured."""
    result = await retrieve_docs("investment analysis SOP")
    assert "content" in result or "error" in result


@pytest.mark.asyncio
async def test_check_github_status_mock():
    """check_github_status returns mock data without a token."""
    result = await check_github_status("HaoZ-Work/trading-system")
    assert "repo" in result or "open_prs" in result or "error" in result


@pytest.mark.asyncio
async def test_check_k8s_status_mock():
    """check_k8s_status returns mock data without Memex configured."""
    result = await check_k8s_status("trading")
    assert "namespace" in result


@pytest.mark.asyncio
async def test_write_tool_raises_approval_error():
    """All write tools must raise WriteToolError."""
    with pytest.raises(WriteToolError):
        await call_tool("write_code", {"file_path": "x.py", "content": "pass"})

    with pytest.raises(WriteToolError):
        await call_tool("create_pr", {"title": "T", "body": "B", "branch": "feat"})

    with pytest.raises(WriteToolError):
        await call_tool("trigger_deploy", {"app_name": "backend", "revision": "main"})


@pytest.mark.asyncio
async def test_write_tools_are_in_requires_approval_set():
    assert "write_code" in REQUIRES_APPROVAL
    assert "create_pr" in REQUIRES_APPROVAL
    assert "trigger_deploy" in REQUIRES_APPROVAL


@pytest.mark.asyncio
async def test_query_db_rejects_non_select():
    """query_db guardrail rejects non-SELECT SQL and returns an error dict."""
    result = await call_tool("query_db", {"sql": "DELETE FROM demo_prices"})
    assert "error" in result
    assert result.get("scope") == "blocked"
    assert result.get("policy") == "query_db_guardrail_v1"


@pytest.mark.asyncio
async def test_unknown_tool():
    result = await call_tool("nonexistent_tool", {})
    assert "error" in result


@pytest.mark.asyncio
async def test_fetch_market_data_parses_yahoo_response(monkeypatch):
    class FakeResponse:
        def raise_for_status(self):
            return None

        def json(self):
            return {
                "chart": {
                    "result": [{
                        "meta": {"currency": "USD"},
                        "timestamp": [1772548200, 1772634600],
                        "indicators": {
                            "quote": [{
                                "close": [180.0, 183.0],
                            }],
                        },
                    }],
                    "error": None,
                },
            }

    class FakeClient:
        def __init__(self, *args, **kwargs):
            pass

        async def __aenter__(self):
            return self

        async def __aexit__(self, *args):
            return None

        async def get(self, *args, **kwargs):
            return FakeResponse()

    monkeypatch.setattr(mcp_client.httpx, "AsyncClient", FakeClient)

    result = await fetch_market_data("NVDA", days=2)

    assert result["source"] == "yahoo_finance"
    assert result["ticker"] == "NVDA"
    assert result["count"] == 2
    assert result["rows"][1]["close"] == 183.0
    assert result["rows"][1]["returns"] == 0.016667
