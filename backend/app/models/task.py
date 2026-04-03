from datetime import datetime
from uuid import UUID, uuid4
from typing import Optional

from sqlmodel import SQLModel, Field


class Task(SQLModel, table=True):
    __tablename__ = "tasks"

    id: UUID = Field(default_factory=uuid4, primary_key=True)
    title: str
    description: str
    status: str = "pending"  # pending | running | completed | failed
    created_at: datetime = Field(default_factory=datetime.utcnow)


# --- Schemas ---

class TaskCreate(SQLModel):
    title: str
    description: str


class TaskRead(SQLModel):
    id: UUID
    title: str
    description: str
    status: str
    created_at: datetime
