from datetime import datetime
from uuid import UUID, uuid4
from typing import Optional, Any

from sqlalchemy import JSON, Column
from sqlalchemy.dialects.postgresql import JSONB
from sqlmodel import SQLModel, Field


class AgentRun(SQLModel, table=True):
    __tablename__ = "agent_runs"

    id: UUID = Field(default_factory=uuid4, primary_key=True)
    task_id: UUID = Field(foreign_key="tasks.id")
    status: str = "pending"  # pending | running | awaiting_approval | completed | failed
    prompt_version_id: Optional[UUID] = Field(default=None, foreign_key="prompt_versions.id")
    rendered_prompt: Optional[str] = None
    final_summary: Optional[str] = None
    created_at: datetime = Field(default_factory=datetime.utcnow)
    completed_at: Optional[datetime] = None


class ToolCall(SQLModel, table=True):
    __tablename__ = "tool_calls"

    id: UUID = Field(default_factory=uuid4, primary_key=True)
    run_id: UUID = Field(foreign_key="agent_runs.id")
    tool_name: str
    input: Optional[Any] = Field(
        default=None,
        sa_column=Column(JSON().with_variant(JSONB, "postgresql")),
    )
    output: Optional[Any] = Field(
        default=None,
        sa_column=Column(JSON().with_variant(JSONB, "postgresql")),
    )
    status: str = "pending"  # pending | running | completed | failed | blocked
    requires_approval: bool = False
    started_at: datetime = Field(default_factory=datetime.utcnow)
    ended_at: Optional[datetime] = None


class ApprovalRequest(SQLModel, table=True):
    __tablename__ = "approval_requests"

    id: UUID = Field(default_factory=uuid4, primary_key=True)
    run_id: UUID = Field(foreign_key="agent_runs.id")
    tool_call_id: Optional[UUID] = Field(default=None, foreign_key="tool_calls.id")
    action_type: str
    payload: Optional[Any] = Field(
        default=None,
        sa_column=Column(JSON().with_variant(JSONB, "postgresql")),
    )
    status: str = "pending"  # pending | approved | rejected
    decided_by: Optional[str] = None
    decided_at: Optional[datetime] = None
    created_at: datetime = Field(default_factory=datetime.utcnow)


# --- Schemas ---

class AgentRunRead(SQLModel):
    id: UUID
    task_id: UUID
    status: str
    prompt_version_id: Optional[UUID]
    rendered_prompt: Optional[str]
    final_summary: Optional[str]
    created_at: datetime
    completed_at: Optional[datetime]


class ToolCallRead(SQLModel):
    id: UUID
    run_id: UUID
    tool_name: str
    input: Optional[Any]
    output: Optional[Any]
    status: str
    requires_approval: bool
    started_at: datetime
    ended_at: Optional[datetime]


class ApprovalRequestRead(SQLModel):
    id: UUID
    run_id: UUID
    tool_call_id: Optional[UUID]
    action_type: str
    payload: Optional[Any]
    status: str
    decided_by: Optional[str]
    decided_at: Optional[datetime]
    created_at: datetime


class ApprovalDecision(SQLModel):
    decided_by: str = "user"
