import httpx

from app.core.config import settings
from app.prompts.role_profiles import DEFAULT_ROLE_PROFILE, normalize_role_profile


async def retrieve_knowledge(
    query: str,
    role_profile: str | None = DEFAULT_ROLE_PROFILE,
    knowledge_scope: str = "research_docs",
) -> dict:
    normalized_role = normalize_role_profile(role_profile)
    if not settings.memex_mcp_url:
        return {
            "content": f"[Memex not configured] Would search for: {query}",
            "source": "mock",
            "role_profile": normalized_role,
            "knowledge_scope": knowledge_scope,
        }

    try:
        async with httpx.AsyncClient(timeout=10) as client:
            resp = await client.post(
                f"{settings.memex_mcp_url}/tools/retrieve_docs",
                json={
                    "query": query,
                    "role_profile": normalized_role,
                    "knowledge_scope": knowledge_scope,
                },
            )
            resp.raise_for_status()
            payload = resp.json()
            if isinstance(payload, dict):
                payload.setdefault("role_profile", normalized_role)
                payload.setdefault("knowledge_scope", knowledge_scope)
            return payload
    except Exception as exc:
        return {
            "content": f"[Doc retrieval error: {exc}]",
            "source": "error",
            "role_profile": normalized_role,
            "knowledge_scope": knowledge_scope,
        }
