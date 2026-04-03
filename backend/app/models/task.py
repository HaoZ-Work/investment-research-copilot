from datetime import datetime
from typing import Optional
from uuid import UUID, uuid4

from sqlmodel import SQLModel, Field

from app.prompts.role_profiles import DEFAULT_ROLE_PROFILE


class Task(SQLModel, table=True):
    __tablename__ = "tasks"

    id: UUID = Field(default_factory=uuid4, primary_key=True)
    title: str
    description: str
    role_profile: str = Field(default=DEFAULT_ROLE_PROFILE, index=True)
    status: str = "pending"  # pending | running | completed | failed
    created_at: datetime = Field(default_factory=datetime.utcnow)


# --- Schemas ---

class TaskCreate(SQLModel):
    title: str
    description: str
    role_profile: str = DEFAULT_ROLE_PROFILE


class TaskRead(SQLModel):
    id: UUID
    title: str
    description: str
    role_profile: str
    status: str
    created_at: datetime
