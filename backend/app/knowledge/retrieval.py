import httpx

from app.core.config import settings
from app.db.database import AsyncSessionLocal
from app.knowledge.service import search_knowledge_chunks
from app.prompts.role_profiles import DEFAULT_ROLE_PROFILE, normalize_role_profile


async def retrieve_knowledge(
    query: str,
    role_profile: str | None = DEFAULT_ROLE_PROFILE,
    knowledge_scope: str | None = None,
    top_k: int = 5,
) -> dict:
    normalized_role = normalize_role_profile(role_profile)
    try:
        async with AsyncSessionLocal() as session:
            search_result = await search_knowledge_chunks(
                session=session,
                query=query,
                role_profile=normalized_role,
                knowledge_scope=knowledge_scope,
                top_k=top_k,
            )
        if search_result.hits:
            return {
                "source": "knowledge_docs",
                "query": query,
                "role_profile": normalized_role,
                "knowledge_scope": knowledge_scope,
                "embedding_provider": search_result.embedding_provider,
                "embedding_model": search_result.embedding_model,
                "content": "\n\n".join(
                    f"[{index + 1}] {hit.document_title} "
                    f"(scope={hit.knowledge_scope}, score={hit.score}, "
                    f"embedding={hit.embedding_provider}/{hit.embedding_model})\n"
                    f"{hit.chunk_text}"
                    for index, hit in enumerate(search_result.hits)
                ),
                "sources": [
                    {
                        "document_id": str(hit.document_id),
                        "document_title": hit.document_title,
                        "knowledge_scope": hit.knowledge_scope,
                        "chunk_index": hit.chunk_index,
                        "score": hit.score,
                        "embedding_provider": hit.embedding_provider,
                        "embedding_model": hit.embedding_model,
                    }
                    for hit in search_result.hits
                ],
            }
    except Exception as exc:
        return {
            "content": f"[Knowledge retrieval error: {exc}]",
            "source": "error",
            "role_profile": normalized_role,
            "knowledge_scope": knowledge_scope,
            "embedding_provider": None,
            "embedding_model": None,
            "sources": [],
        }

    if not settings.memex_mcp_url:
        return {
            "content": f"[Knowledge base empty and Memex not configured] Would search for: {query}",
            "source": "mock",
            "role_profile": normalized_role,
            "knowledge_scope": knowledge_scope,
            "embedding_provider": None,
            "embedding_model": None,
            "sources": [],
        }

    try:
        async with httpx.AsyncClient(timeout=10) as client:
            resp = await client.post(
                f"{settings.memex_mcp_url}/tools/retrieve_docs",
                json={
                    "query": query,
                    "role_profile": normalized_role,
                    "knowledge_scope": knowledge_scope,
                    "top_k": top_k,
                },
            )
            resp.raise_for_status()
            payload = resp.json()
            if isinstance(payload, dict):
                payload.setdefault("role_profile", normalized_role)
                payload.setdefault("knowledge_scope", knowledge_scope)
                payload.setdefault("embedding_provider", None)
                payload.setdefault("embedding_model", None)
                payload.setdefault("sources", [])
            return payload
    except Exception as exc:
        return {
            "content": f"[Doc retrieval error: {exc}]",
            "source": "error",
            "role_profile": normalized_role,
            "knowledge_scope": knowledge_scope,
            "embedding_provider": None,
            "embedding_model": None,
            "sources": [],
        }
