from datetime import datetime
from typing import Optional
from uuid import UUID, uuid4

from sqlalchemy import Column, JSON
from sqlmodel import Field, SQLModel

from app.prompts.role_profiles import DEFAULT_ROLE_PROFILE


DEFAULT_KNOWLEDGE_SCOPE = "research_methodology"
KNOWLEDGE_STATUS_DRAFT = "draft"
KNOWLEDGE_STATUS_PUBLISHED = "published"


class KnowledgeDocument(SQLModel, table=True):
    __tablename__ = "knowledge_documents"

    id: UUID = Field(default_factory=uuid4, primary_key=True)
    title: str = Field(index=True, unique=True)
    content_md: str
    role_profile: str = Field(default=DEFAULT_ROLE_PROFILE, index=True)
    knowledge_scope: str = Field(default=DEFAULT_KNOWLEDGE_SCOPE, index=True)
    tags: list[str] = Field(default_factory=list, sa_column=Column(JSON))
    status: str = Field(default=KNOWLEDGE_STATUS_DRAFT, index=True)
    created_at: datetime = Field(default_factory=datetime.utcnow)
    updated_at: datetime = Field(default_factory=datetime.utcnow)
    indexed_at: Optional[datetime] = None


class KnowledgeChunk(SQLModel, table=True):
    __tablename__ = "knowledge_chunks"

    id: UUID = Field(default_factory=uuid4, primary_key=True)
    document_id: UUID = Field(foreign_key="knowledge_documents.id", index=True)
    role_profile: str = Field(default=DEFAULT_ROLE_PROFILE, index=True)
    knowledge_scope: str = Field(default=DEFAULT_KNOWLEDGE_SCOPE, index=True)
    chunk_index: int
    chunk_text: str
    token_text: str
    embedding_provider: str = Field(default="local_hashing", index=True)
    embedding_model: str = Field(default="hashing-1536", index=True)
    embedding_dim: int = Field(default=1536)
    created_at: datetime = Field(default_factory=datetime.utcnow)


class KnowledgeDocumentCreate(SQLModel):
    title: str
    content_md: str
    role_profile: str = DEFAULT_ROLE_PROFILE
    knowledge_scope: str = DEFAULT_KNOWLEDGE_SCOPE
    tags: list[str] = Field(default_factory=list)
    status: str = KNOWLEDGE_STATUS_DRAFT


class KnowledgeDocumentUpdate(SQLModel):
    title: str
    content_md: str
    role_profile: str = DEFAULT_ROLE_PROFILE
    knowledge_scope: str = DEFAULT_KNOWLEDGE_SCOPE
    tags: list[str] = Field(default_factory=list)
    status: str = KNOWLEDGE_STATUS_DRAFT


class KnowledgeDocumentRead(SQLModel):
    id: UUID
    title: str
    content_md: str
    role_profile: str
    knowledge_scope: str
    tags: list[str]
    status: str
    created_at: datetime
    updated_at: datetime
    indexed_at: Optional[datetime]


class KnowledgeSearchRequest(SQLModel):
    query: str
    role_profile: str = DEFAULT_ROLE_PROFILE
    knowledge_scope: Optional[str] = None
    top_k: int = 5


class KnowledgeSearchHit(SQLModel):
    document_id: UUID
    document_title: str
    role_profile: str
    knowledge_scope: str
    chunk_index: int
    chunk_text: str
    score: float
    embedding_provider: str
    embedding_model: str


class KnowledgeSearchResponse(SQLModel):
    query: str
    role_profile: str
    knowledge_scope: Optional[str]
    embedding_provider: str
    embedding_model: str
    hits: list[KnowledgeSearchHit]
