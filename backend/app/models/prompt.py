from typing import Optional
from datetime import datetime
from uuid import UUID, uuid4

from sqlmodel import SQLModel, Field


PROMPT_KIND_ROLE = "role_prompt"
PROMPT_KIND_TASK = "task_template"
SUPPORTED_PROMPT_KINDS = {PROMPT_KIND_ROLE, PROMPT_KIND_TASK}


class PromptTemplate(SQLModel, table=True):
    __tablename__ = "prompt_templates"

    id: UUID = Field(default_factory=uuid4, primary_key=True)
    name: str = Field(unique=True)
    task_type: str
    prompt_kind: str = Field(default=PROMPT_KIND_ROLE, index=True)
    description: Optional[str] = None
    created_at: datetime = Field(default_factory=datetime.utcnow)


class PromptVersion(SQLModel, table=True):
    __tablename__ = "prompt_versions"

    id: UUID = Field(default_factory=uuid4, primary_key=True)
    template_id: UUID = Field(foreign_key="prompt_templates.id")
    version: int
    content: str
    is_active: bool = False
    created_at: datetime = Field(default_factory=datetime.utcnow)


# --- Request / Response schemas ---

class PromptTemplateCreate(SQLModel):
    name: str
    task_type: str
    prompt_kind: str = PROMPT_KIND_ROLE
    description: Optional[str] = None


class PromptVersionCreate(SQLModel):
    content: str


class PromptTemplateRead(SQLModel):
    id: UUID
    name: str
    task_type: str
    prompt_kind: str
    description: Optional[str]
    created_at: datetime


class PromptVersionRead(SQLModel):
    id: UUID
    template_id: UUID
    version: int
    content: str
    is_active: bool
    created_at: datetime


class PromptSuggestionRead(SQLModel):
    template_id: UUID
    role_profile: str
    title: str
    description: Optional[str]
    content: str
    version_id: UUID
    version: int
