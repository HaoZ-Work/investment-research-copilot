import re
from datetime import datetime

from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession
from sqlmodel import delete, select

from app.models.knowledge import (
    KNOWLEDGE_STATUS_PUBLISHED,
    KnowledgeChunk,
    KnowledgeDocument,
    KnowledgeSearchHit,
    KnowledgeSearchResponse,
)
from app.prompts.role_profiles import normalize_role_profile
from app.services.embedding_provider import embed_texts, tokenize_text

MAX_CHUNK_CHARS = 900


def format_vector(values: list[float]) -> str:
    return "[" + ",".join(f"{value:.8f}" for value in values) + "]"


def chunk_markdown(content_md: str, max_chars: int = MAX_CHUNK_CHARS) -> list[str]:
    blocks = [block.strip() for block in re.split(r"\n\s*\n", content_md) if block.strip()]
    if not blocks:
        return []

    chunks: list[str] = []
    current = ""
    for block in blocks:
        if not current:
            current = block
            continue
        if len(current) + len(block) + 2 <= max_chars:
            current = f"{current}\n\n{block}"
        else:
            chunks.append(current)
            current = block
    if current:
        chunks.append(current)
    return chunks


async def rebuild_document_chunks(session: AsyncSession, document: KnowledgeDocument) -> int:
    await session.execute(delete(KnowledgeChunk).where(KnowledgeChunk.document_id == document.id))

    if document.status != KNOWLEDGE_STATUS_PUBLISHED:
        document.indexed_at = None
        session.add(document)
        await session.commit()
        await session.refresh(document)
        return 0

    chunks = chunk_markdown(document.content_md)
    embedding_batch = embed_texts([
        f"{document.title}\n{chunk_text}"
        for chunk_text in chunks
    ])
    for index, chunk_text in enumerate(chunks):
        chunk_tokens = " ".join(tokenize_text(f"{document.title}\n{chunk_text}"))
        chunk_embedding = format_vector(embedding_batch.vectors[index])
        await session.execute(
            text("""
                INSERT INTO knowledge_chunks (
                    id, document_id, role_profile, knowledge_scope,
                    chunk_index, chunk_text, token_text, embedding,
                    embedding_provider, embedding_model, embedding_dim,
                    created_at
                )
                VALUES (
                    gen_random_uuid(), :document_id, :role_profile, :knowledge_scope,
                    :chunk_index, :chunk_text, :token_text,
                    CAST(:embedding AS vector),
                    :embedding_provider, :embedding_model, :embedding_dim,
                    NOW()
                )
            """),
            {
                "document_id": document.id,
                "role_profile": document.role_profile,
                "knowledge_scope": document.knowledge_scope,
                "chunk_index": index,
                "chunk_text": chunk_text,
                "token_text": chunk_tokens,
                "embedding": chunk_embedding,
                "embedding_provider": embedding_batch.provider,
                "embedding_model": embedding_batch.model,
                "embedding_dim": embedding_batch.dim,
            },
        )

    document.indexed_at = datetime.utcnow()
    session.add(document)
    await session.commit()
    await session.refresh(document)
    return len(chunks)


async def reindex_all_documents(session: AsyncSession) -> int:
    result = await session.execute(
        select(KnowledgeDocument).where(KnowledgeDocument.status == KNOWLEDGE_STATUS_PUBLISHED)
    )
    documents = result.scalars().all()
    total_chunks = 0
    for document in documents:
        total_chunks += await rebuild_document_chunks(session, document)
    return total_chunks


async def search_knowledge_chunks(
    session: AsyncSession,
    query: str,
    role_profile: str | None,
    knowledge_scope: str | None = None,
    top_k: int = 5,
) -> KnowledgeSearchResponse:
    normalized_role = normalize_role_profile(role_profile)
    query_embedding_batch = embed_texts([query])
    query_embedding = format_vector(query_embedding_batch.vectors[0])
    if knowledge_scope:
        result = await session.execute(
            text("""
                SELECT
                    kc.document_id,
                    kd.title AS document_title,
                    kc.role_profile,
                    kc.knowledge_scope,
                    kc.chunk_index,
                    kc.chunk_text,
                    kc.embedding_provider,
                    kc.embedding_model,
                    1 - (kc.embedding <=> CAST(:query_embedding AS vector)) AS score
                FROM knowledge_chunks kc
                JOIN knowledge_documents kd ON kd.id = kc.document_id
                WHERE kc.role_profile = :role_profile
                  AND kc.knowledge_scope = :knowledge_scope
                  AND kc.embedding_provider = :embedding_provider
                  AND kc.embedding_model = :embedding_model
                  AND kc.embedding IS NOT NULL
                ORDER BY kc.embedding <=> CAST(:query_embedding AS vector)
                LIMIT :top_k
            """),
            {
                "query_embedding": query_embedding,
                "role_profile": normalized_role,
                "knowledge_scope": knowledge_scope,
                "embedding_provider": query_embedding_batch.provider,
                "embedding_model": query_embedding_batch.model,
                "top_k": max(top_k, 1),
            },
        )
    else:
        result = await session.execute(
            text("""
                SELECT
                    kc.document_id,
                    kd.title AS document_title,
                    kc.role_profile,
                    kc.knowledge_scope,
                    kc.chunk_index,
                    kc.chunk_text,
                    kc.embedding_provider,
                    kc.embedding_model,
                    1 - (kc.embedding <=> CAST(:query_embedding AS vector)) AS score
                FROM knowledge_chunks kc
                JOIN knowledge_documents kd ON kd.id = kc.document_id
                WHERE kc.role_profile = :role_profile
                  AND kc.embedding_provider = :embedding_provider
                  AND kc.embedding_model = :embedding_model
                  AND kc.embedding IS NOT NULL
                ORDER BY kc.embedding <=> CAST(:query_embedding AS vector)
                LIMIT :top_k
            """),
            {
                "query_embedding": query_embedding,
                "role_profile": normalized_role,
                "embedding_provider": query_embedding_batch.provider,
                "embedding_model": query_embedding_batch.model,
                "top_k": max(top_k, 1),
            },
        )

    scored_hits = [
        KnowledgeSearchHit(
            document_id=row.document_id,
            document_title=row.document_title,
            role_profile=row.role_profile,
            knowledge_scope=row.knowledge_scope,
            chunk_index=row.chunk_index,
            chunk_text=row.chunk_text,
            score=round(float(row.score or 0.0), 6),
            embedding_provider=row.embedding_provider,
            embedding_model=row.embedding_model,
        )
        for row in result
        if float(row.score or 0.0) > 0
    ]
    return KnowledgeSearchResponse(
        query=query,
        role_profile=normalized_role,
        knowledge_scope=knowledge_scope,
        embedding_provider=query_embedding_batch.provider,
        embedding_model=query_embedding_batch.model,
        hits=scored_hits,
    )
