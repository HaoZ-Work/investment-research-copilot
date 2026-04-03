import pytest

from app.knowledge.retrieval import retrieve_knowledge
from app.prompts.role_profiles import FINANCIAL_RESEARCHER


@pytest.mark.asyncio
async def test_retrieve_knowledge_returns_mock_payload_with_role_metadata():
    result = await retrieve_knowledge(
        query="portfolio research SOP",
        role_profile=FINANCIAL_RESEARCHER,
        knowledge_scope="research_docs",
    )

    assert "content" in result or "error" in result
    assert result["role_profile"] == FINANCIAL_RESEARCHER
    assert result["knowledge_scope"] == "research_docs"
