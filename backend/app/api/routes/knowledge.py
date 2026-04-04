from datetime import datetime
from typing import List
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.ext.asyncio import AsyncSession
from sqlmodel import select

from app.db.database import get_session
from app.knowledge.service import rebuild_document_chunks, reindex_all_documents, search_knowledge_chunks
from app.models.knowledge import (
    KNOWLEDGE_STATUS_DRAFT,
    KNOWLEDGE_STATUS_PUBLISHED,
    KnowledgeChunk,
    KnowledgeDocument,
    KnowledgeDocumentCreate,
    KnowledgeDocumentRead,
    KnowledgeDocumentUpdate,
    KnowledgeSearchRequest,
    KnowledgeSearchResponse,
)
from app.prompts.role_profiles import normalize_role_profile

router = APIRouter()
SUPPORTED_STATUSES = {KNOWLEDGE_STATUS_DRAFT, KNOWLEDGE_STATUS_PUBLISHED}


def normalize_document_payload(
    payload: KnowledgeDocumentCreate | KnowledgeDocumentUpdate,
) -> dict:
    if payload.status not in SUPPORTED_STATUSES:
        raise HTTPException(status_code=400, detail="Unsupported knowledge document status")
    return {
        **payload.model_dump(exclude={"role_profile"}),
        "role_profile": normalize_role_profile(payload.role_profile),
    }


@router.get("/docs", response_model=List[KnowledgeDocumentRead])
async def list_documents(
    role_profile: str | None = None,
    knowledge_scope: str | None = None,
    status: str | None = None,
    session: AsyncSession = Depends(get_session),
):
    query = select(KnowledgeDocument).order_by(KnowledgeDocument.updated_at.desc())
    if role_profile:
        query = query.where(KnowledgeDocument.role_profile == normalize_role_profile(role_profile))
    if knowledge_scope:
        query = query.where(KnowledgeDocument.knowledge_scope == knowledge_scope)
    if status:
        if status not in SUPPORTED_STATUSES:
            raise HTTPException(status_code=400, detail="Unsupported knowledge document status")
        query = query.where(KnowledgeDocument.status == status)

    result = await session.execute(query)
    return result.scalars().all()


@router.post("/docs", response_model=KnowledgeDocumentRead, status_code=201)
async def create_document(
    body: KnowledgeDocumentCreate,
    session: AsyncSession = Depends(get_session),
):
    document = KnowledgeDocument(**normalize_document_payload(body))
    document.updated_at = datetime.utcnow()
    session.add(document)
    await session.commit()
    await session.refresh(document)
    if document.status == KNOWLEDGE_STATUS_PUBLISHED:
        await rebuild_document_chunks(session, document)
    return document


@router.get("/docs/{document_id}", response_model=KnowledgeDocumentRead)
async def get_document(
    document_id: UUID,
    session: AsyncSession = Depends(get_session),
):
    document = await session.get(KnowledgeDocument, document_id)
    if not document:
        raise HTTPException(status_code=404, detail="Document not found")
    return document


@router.put("/docs/{document_id}", response_model=KnowledgeDocumentRead)
async def update_document(
    document_id: UUID,
    body: KnowledgeDocumentUpdate,
    session: AsyncSession = Depends(get_session),
):
    document = await session.get(KnowledgeDocument, document_id)
    if not document:
        raise HTTPException(status_code=404, detail="Document not found")

    for key, value in normalize_document_payload(body).items():
        setattr(document, key, value)
    document.updated_at = datetime.utcnow()
    session.add(document)
    await session.commit()
    await session.refresh(document)
    if document.status == KNOWLEDGE_STATUS_PUBLISHED:
        await rebuild_document_chunks(session, document)
    return document


@router.post("/docs/{document_id}/publish", response_model=KnowledgeDocumentRead)
async def publish_document(
    document_id: UUID,
    session: AsyncSession = Depends(get_session),
):
    document = await session.get(KnowledgeDocument, document_id)
    if not document:
        raise HTTPException(status_code=404, detail="Document not found")

    document.status = KNOWLEDGE_STATUS_PUBLISHED
    document.updated_at = datetime.utcnow()
    session.add(document)
    await session.commit()
    await session.refresh(document)
    await rebuild_document_chunks(session, document)
    return document


@router.delete("/docs/{document_id}", status_code=204)
async def delete_document(
    document_id: UUID,
    session: AsyncSession = Depends(get_session),
):
    document = await session.get(KnowledgeDocument, document_id)
    if not document:
        raise HTTPException(status_code=404, detail="Document not found")

    chunks_result = await session.execute(
        select(KnowledgeChunk).where(KnowledgeChunk.document_id == document_id)
    )
    for chunk in chunks_result.scalars().all():
        await session.delete(chunk)

    await session.delete(document)
    await session.commit()


@router.post("/reindex")
async def reindex_documents(session: AsyncSession = Depends(get_session)):
    chunk_count = await reindex_all_documents(session)
    return {"status": "ok", "chunk_count": chunk_count}


@router.post("/search", response_model=KnowledgeSearchResponse)
async def search_knowledge(
    body: KnowledgeSearchRequest,
    session: AsyncSession = Depends(get_session),
):
    if not body.query.strip():
        raise HTTPException(status_code=400, detail="query is required")

    return await search_knowledge_chunks(
        session=session,
        query=body.query,
        role_profile=body.role_profile,
        knowledge_scope=body.knowledge_scope,
        top_k=body.top_k,
    )
