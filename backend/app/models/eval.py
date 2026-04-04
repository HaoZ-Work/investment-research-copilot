from datetime import datetime
from typing import Optional
from uuid import UUID, uuid4

from sqlmodel import SQLModel, Field


class BenchmarkTask(SQLModel, table=True):
    __tablename__ = "benchmark_tasks"

    id: UUID = Field(default_factory=uuid4, primary_key=True)
    title: str
    input_text: str
    role_profile: str = "financial_researcher"
    notes: Optional[str] = None
    created_at: datetime = Field(default_factory=datetime.utcnow)


class EvalRun(SQLModel, table=True):
    __tablename__ = "eval_runs"

    id: UUID = Field(default_factory=uuid4, primary_key=True)
    name: str
    eval_type: str = "role_prompt"  # role_prompt | task_template
    version_a_id: UUID = Field(foreign_key="prompt_versions.id")
    version_b_id: UUID = Field(foreign_key="prompt_versions.id")
    status: str = "pending"  # pending | running | completed | failed
    created_at: datetime = Field(default_factory=datetime.utcnow)
    completed_at: Optional[datetime] = None


class EvalRunItem(SQLModel, table=True):
    __tablename__ = "eval_run_items"

    id: UUID = Field(default_factory=uuid4, primary_key=True)
    eval_run_id: UUID = Field(foreign_key="eval_runs.id")
    # nullable for task_template eval (no fixed benchmark task)
    benchmark_task_id: Optional[UUID] = Field(default=None, foreign_key="benchmark_tasks.id")
    prompt_version_id: UUID = Field(foreign_key="prompt_versions.id")
    run_id: Optional[UUID] = Field(default=None, foreign_key="agent_runs.id")
    tool_call_count: Optional[int] = None
    tool_success_rate: Optional[float] = None
    final_summary_length: Optional[int] = None
    task_completed: Optional[bool] = None
    duration_seconds: Optional[float] = None
    status: str = "pending"  # pending | running | completed | failed
    error: Optional[str] = None
