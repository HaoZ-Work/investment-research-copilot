from datetime import datetime
from typing import List, Optional
from uuid import UUID

from fastapi import APIRouter, BackgroundTasks, Depends, HTTPException
from sqlalchemy.ext.asyncio import AsyncSession
from sqlmodel import SQLModel, select

from app.db.database import get_session
from app.models.eval import BenchmarkTask, EvalRun, EvalRunItem
from app.models.prompt import PromptVersion
from app.services.eval_service import run_eval

router = APIRouter()


# ---------------------------------------------------------------------------
# Response schemas
# ---------------------------------------------------------------------------


class BenchmarkTaskRead(SQLModel):
    id: UUID
    title: str
    input_text: str
    role_profile: str
    notes: Optional[str]
    created_at: datetime


class EvalRunItemRead(SQLModel):
    id: UUID
    eval_run_id: UUID
    benchmark_task_id: Optional[UUID] = None
    benchmark_task_title: Optional[str] = None
    prompt_version_id: UUID
    run_id: Optional[UUID]
    tool_call_count: Optional[int]
    tool_success_rate: Optional[float]
    final_summary_length: Optional[int]
    task_completed: Optional[bool]
    duration_seconds: Optional[float]
    status: str
    error: Optional[str]


class EvalRunRead(SQLModel):
    id: UUID
    name: str
    eval_type: str
    version_a_id: UUID
    version_b_id: UUID
    status: str
    created_at: datetime
    completed_at: Optional[datetime]
    items: List[EvalRunItemRead] = []


class EvalRunCreate(SQLModel):
    name: str
    eval_type: str = "role_prompt"  # role_prompt | task_template
    version_a_id: UUID
    version_b_id: UUID


# ---------------------------------------------------------------------------
# Routes
# ---------------------------------------------------------------------------


@router.get("/benchmark-tasks", response_model=List[BenchmarkTaskRead])
async def list_benchmark_tasks(session: AsyncSession = Depends(get_session)):
    result = await session.execute(
        select(BenchmarkTask).order_by(BenchmarkTask.created_at)
    )
    return result.scalars().all()


@router.post("/runs", response_model=EvalRunRead, status_code=202)
async def create_eval_run(
    body: EvalRunCreate,
    background_tasks: BackgroundTasks,
    session: AsyncSession = Depends(get_session),
):
    if body.eval_type not in ("role_prompt", "task_template"):
        raise HTTPException(status_code=400, detail="eval_type must be role_prompt or task_template")

    # Create EvalRun
    eval_run = EvalRun(
        name=body.name,
        eval_type=body.eval_type,
        version_a_id=body.version_a_id,
        version_b_id=body.version_b_id,
        status="pending",
    )
    session.add(eval_run)
    await session.flush()

    if body.eval_type == "role_prompt":
        # role_prompt: 3 benchmark tasks × 2 versions = 6 items
        result = await session.execute(
            select(BenchmarkTask).order_by(BenchmarkTask.created_at)
        )
        benchmarks = result.scalars().all()
        if not benchmarks:
            raise HTTPException(
                status_code=400,
                detail="No benchmark tasks found. Run scripts/seed_benchmark_tasks.py first.",
            )
        for version_id in [body.version_a_id, body.version_b_id]:
            for benchmark in benchmarks:
                session.add(EvalRunItem(
                    eval_run_id=eval_run.id,
                    benchmark_task_id=benchmark.id,
                    prompt_version_id=version_id,
                    status="pending",
                ))
    else:
        # task_template: each version runs once (version content = task description)
        # Validate both versions exist
        for v_id in [body.version_a_id, body.version_b_id]:
            if not await session.get(PromptVersion, v_id):
                raise HTTPException(status_code=404, detail=f"PromptVersion {v_id} not found")
        for version_id in [body.version_a_id, body.version_b_id]:
            session.add(EvalRunItem(
                eval_run_id=eval_run.id,
                benchmark_task_id=None,
                prompt_version_id=version_id,
                status="pending",
            ))

    await session.commit()
    await session.refresh(eval_run)

    background_tasks.add_task(run_eval, str(eval_run.id))

    return EvalRunRead(
        id=eval_run.id,
        name=eval_run.name,
        eval_type=eval_run.eval_type,
        version_a_id=eval_run.version_a_id,
        version_b_id=eval_run.version_b_id,
        status=eval_run.status,
        created_at=eval_run.created_at,
        completed_at=eval_run.completed_at,
        items=[],
    )


@router.get("/runs", response_model=List[EvalRunRead])
async def list_eval_runs(session: AsyncSession = Depends(get_session)):
    result = await session.execute(
        select(EvalRun).order_by(EvalRun.created_at.desc())
    )
    runs = result.scalars().all()
    return [
        EvalRunRead(
            id=r.id,
            name=r.name,
            eval_type=r.eval_type,
            version_a_id=r.version_a_id,
            version_b_id=r.version_b_id,
            status=r.status,
            created_at=r.created_at,
            completed_at=r.completed_at,
            items=[],
        )
        for r in runs
    ]


@router.get("/runs/{eval_run_id}", response_model=EvalRunRead)
async def get_eval_run(
    eval_run_id: UUID, session: AsyncSession = Depends(get_session)
):
    eval_run = await session.get(EvalRun, eval_run_id)
    if not eval_run:
        raise HTTPException(status_code=404, detail="EvalRun not found")

    # Fetch items with benchmark titles
    items_result = await session.execute(
        select(EvalRunItem).where(EvalRunItem.eval_run_id == eval_run_id)
    )
    items = items_result.scalars().all()

    # Fetch benchmark titles in one query (task_template items have no benchmark_task_id)
    benchmark_ids = list({item.benchmark_task_id for item in items if item.benchmark_task_id})
    titles: dict[UUID, str] = {}
    if benchmark_ids:
        bq = await session.execute(
            select(BenchmarkTask).where(BenchmarkTask.id.in_(benchmark_ids))
        )
        for b in bq.scalars().all():
            titles[b.id] = b.title

    item_reads = [
        EvalRunItemRead(
            id=item.id,
            eval_run_id=item.eval_run_id,
            benchmark_task_id=item.benchmark_task_id,
            benchmark_task_title=titles.get(item.benchmark_task_id),
            prompt_version_id=item.prompt_version_id,
            run_id=item.run_id,
            tool_call_count=item.tool_call_count,
            tool_success_rate=item.tool_success_rate,
            final_summary_length=item.final_summary_length,
            task_completed=item.task_completed,
            duration_seconds=item.duration_seconds,
            status=item.status,
            error=item.error,
        )
        for item in items
    ]

    return EvalRunRead(
        id=eval_run.id,
        name=eval_run.name,
        eval_type=eval_run.eval_type,
        version_a_id=eval_run.version_a_id,
        version_b_id=eval_run.version_b_id,
        status=eval_run.status,
        created_at=eval_run.created_at,
        completed_at=eval_run.completed_at,
        items=item_reads,
    )
