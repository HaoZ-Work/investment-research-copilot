"""
Tests for retrieve_knowledge — the Knowledge Layer retrieval entry point.

Mocking strategy: patch app.knowledge.retrieval.search_knowledge_chunks
so no real DB or embedding calls are made. Also patch AsyncSessionLocal
in the retrieval module to use the test session_factory.
"""

from types import SimpleNamespace
from uuid import uuid4

import pytest

from app.models.knowledge import KnowledgeSearchHit, KnowledgeSearchResponse
from app.prompts.role_profiles import FINANCIAL_RESEARCHER, FINANCIAL_DATA_ENGINEER


def _make_hit(text: str = "chunk text") -> KnowledgeSearchHit:
    return KnowledgeSearchHit(
        document_id=uuid4(),
        document_title="Test Doc",
        role_profile=FINANCIAL_RESEARCHER,
        knowledge_scope="research_methodology",
        chunk_index=0,
        chunk_text=text,
        score=0.92,
        embedding_provider="api-proxy-embedding",
        embedding_model="text-embedding-3-small",
    )


def _make_response(hits: list[KnowledgeSearchHit]) -> KnowledgeSearchResponse:
    return KnowledgeSearchResponse(
        query="test query",
        role_profile=FINANCIAL_RESEARCHER,
        knowledge_scope=None,
        embedding_provider="api-proxy-embedding",
        embedding_model="text-embedding-3-small",
        hits=hits,
    )


# ---------------------------------------------------------------------------
# Happy path — hits found
# ---------------------------------------------------------------------------


@pytest.mark.asyncio
async def test_retrieve_knowledge_returns_knowledge_docs_source(
    monkeypatch, session_factory
):
    hit = _make_hit("DCF model walkthrough")
    fake_response = _make_response([hit])

    async def fake_search(session, query, role_profile, knowledge_scope, top_k):
        return fake_response

    monkeypatch.setattr(
        "app.knowledge.retrieval.AsyncSessionLocal", session_factory
    )
    monkeypatch.setattr(
        "app.knowledge.retrieval.search_knowledge_chunks", fake_search
    )

    from app.knowledge.retrieval import retrieve_knowledge
    result = await retrieve_knowledge(
        query="DCF model", role_profile=FINANCIAL_RESEARCHER
    )

    assert result["source"] == "knowledge_docs"
    assert "DCF model walkthrough" in result["content"]
    assert result["role_profile"] == FINANCIAL_RESEARCHER
    assert len(result["sources"]) == 1
    src = result["sources"][0]
    assert "document_id" in src
    assert "document_title" in src
    assert "score" in src
    assert "chunk_index" in src
    assert src["embedding_provider"] == "api-proxy-embedding"


@pytest.mark.asyncio
async def test_retrieve_knowledge_multiple_hits_all_in_content(
    monkeypatch, session_factory
):
    hits = [_make_hit("First chunk"), _make_hit("Second chunk")]
    fake_response = _make_response(hits)

    async def fake_search(session, query, role_profile, knowledge_scope, top_k):
        return fake_response

    monkeypatch.setattr(
        "app.knowledge.retrieval.AsyncSessionLocal", session_factory
    )
    monkeypatch.setattr(
        "app.knowledge.retrieval.search_knowledge_chunks", fake_search
    )

    from app.knowledge.retrieval import retrieve_knowledge
    result = await retrieve_knowledge("any query")

    assert "First chunk" in result["content"]
    assert "Second chunk" in result["content"]
    assert len(result["sources"]) == 2


# ---------------------------------------------------------------------------
# Empty KB — falls back to mock
# ---------------------------------------------------------------------------


@pytest.mark.asyncio
async def test_retrieve_knowledge_empty_db_returns_mock(
    monkeypatch, session_factory
):
    async def fake_search(session, query, role_profile, knowledge_scope, top_k):
        return _make_response([])

    monkeypatch.setattr(
        "app.knowledge.retrieval.AsyncSessionLocal", session_factory
    )
    monkeypatch.setattr(
        "app.knowledge.retrieval.search_knowledge_chunks", fake_search
    )
    # Ensure memex_mcp_url is falsy
    from app.core.config import settings
    monkeypatch.setattr(settings, "memex_mcp_url", "")

    from app.knowledge.retrieval import retrieve_knowledge
    result = await retrieve_knowledge("portfolio rebalancing")

    assert result["source"] == "mock"
    assert "Would search for" in result["content"]


# ---------------------------------------------------------------------------
# Role profile normalization
# ---------------------------------------------------------------------------


@pytest.mark.asyncio
async def test_retrieve_knowledge_normalizes_unknown_role(
    monkeypatch, session_factory
):
    captured: dict = {}

    async def fake_search(session, query, role_profile, knowledge_scope, top_k):
        captured["role_profile"] = role_profile
        return _make_response([])

    monkeypatch.setattr(
        "app.knowledge.retrieval.AsyncSessionLocal", session_factory
    )
    monkeypatch.setattr(
        "app.knowledge.retrieval.search_knowledge_chunks", fake_search
    )
    from app.core.config import settings
    monkeypatch.setattr(settings, "memex_mcp_url", "")

    from app.knowledge.retrieval import retrieve_knowledge
    await retrieve_knowledge("test", role_profile="unknown_role")

    assert captured["role_profile"] == FINANCIAL_RESEARCHER


@pytest.mark.asyncio
async def test_retrieve_knowledge_passes_knowledge_scope(
    monkeypatch, session_factory
):
    captured: dict = {}

    async def fake_search(session, query, role_profile, knowledge_scope, top_k):
        captured["knowledge_scope"] = knowledge_scope
        return _make_response([])

    monkeypatch.setattr(
        "app.knowledge.retrieval.AsyncSessionLocal", session_factory
    )
    monkeypatch.setattr(
        "app.knowledge.retrieval.search_knowledge_chunks", fake_search
    )
    from app.core.config import settings
    monkeypatch.setattr(settings, "memex_mcp_url", "")

    from app.knowledge.retrieval import retrieve_knowledge
    await retrieve_knowledge(
        "runbook check", knowledge_scope="data_quality_runbook"
    )

    assert captured["knowledge_scope"] == "data_quality_runbook"


@pytest.mark.asyncio
async def test_retrieve_knowledge_engineer_role_passes_through(
    monkeypatch, session_factory
):
    captured: dict = {}

    async def fake_search(session, query, role_profile, knowledge_scope, top_k):
        captured["role_profile"] = role_profile
        return _make_response([])

    monkeypatch.setattr(
        "app.knowledge.retrieval.AsyncSessionLocal", session_factory
    )
    monkeypatch.setattr(
        "app.knowledge.retrieval.search_knowledge_chunks", fake_search
    )
    from app.core.config import settings
    monkeypatch.setattr(settings, "memex_mcp_url", "")

    from app.knowledge.retrieval import retrieve_knowledge
    await retrieve_knowledge("freshness check", role_profile=FINANCIAL_DATA_ENGINEER)

    assert captured["role_profile"] == FINANCIAL_DATA_ENGINEER


# ---------------------------------------------------------------------------
# Error handling
# ---------------------------------------------------------------------------


@pytest.mark.asyncio
async def test_retrieve_knowledge_db_exception_returns_error(
    monkeypatch, session_factory
):
    async def boom(session, query, role_profile, knowledge_scope, top_k):
        raise RuntimeError("pgvector unavailable")

    monkeypatch.setattr(
        "app.knowledge.retrieval.AsyncSessionLocal", session_factory
    )
    monkeypatch.setattr("app.knowledge.retrieval.search_knowledge_chunks", boom)

    from app.knowledge.retrieval import retrieve_knowledge
    result = await retrieve_knowledge("anything")

    assert result["source"] == "error"
    assert "Knowledge retrieval error" in result["content"]
    assert result["sources"] == []
