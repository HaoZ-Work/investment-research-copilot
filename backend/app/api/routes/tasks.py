from typing import List
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, BackgroundTasks, Response
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import text
from sqlmodel import select

from app.db.database import get_session
from app.models.task import Task, TaskCreate, TaskRead
from app.models.agent_run import AgentRun, AgentRunRead
from app.agent.agent_orchestrator import AgentOrchestrator

router = APIRouter()


@router.post("", response_model=TaskRead, status_code=201)
async def create_task(body: TaskCreate, session: AsyncSession = Depends(get_session)):
    task = Task(**body.model_dump())
    session.add(task)
    await session.commit()
    await session.refresh(task)
    return task


@router.get("", response_model=List[TaskRead])
async def list_tasks(session: AsyncSession = Depends(get_session)):
    result = await session.execute(select(Task).order_by(Task.created_at.desc()))
    return result.scalars().all()


@router.get("/{task_id}", response_model=TaskRead)
async def get_task(task_id: UUID, session: AsyncSession = Depends(get_session)):
    task = await session.get(Task, task_id)
    if not task:
        raise HTTPException(status_code=404, detail="Task not found")
    return task


@router.get("/{task_id}/latest-run", response_model=AgentRunRead)
async def get_latest_run_for_task(
    task_id: UUID,
    session: AsyncSession = Depends(get_session),
):
    task = await session.get(Task, task_id)
    if not task:
        raise HTTPException(status_code=404, detail="Task not found")

    result = await session.execute(
        select(AgentRun)
        .where(AgentRun.task_id == task_id)
        .order_by(AgentRun.created_at.desc())
        .limit(1)
    )
    run = result.scalars().first()
    if not run:
        raise HTTPException(status_code=404, detail="Run not found")
    return run


@router.delete("/{task_id}", status_code=204)
async def delete_task(task_id: UUID, session: AsyncSession = Depends(get_session)):
    task = await session.get(Task, task_id)
    if not task:
        raise HTTPException(status_code=404, detail="Task not found")
    # Nullify eval_run_items.run_id references before cascade-deleting runs
    await session.execute(
        text("""
            UPDATE eval_run_items SET run_id = NULL
            WHERE run_id IN (SELECT id FROM agent_runs WHERE task_id = :task_id)
        """),
        {"task_id": task_id},
    )
    await session.delete(task)
    await session.commit()
    return Response(status_code=204)


@router.post("/{task_id}/run", response_model=AgentRunRead, status_code=202)
async def run_task(
    task_id: UUID,
    background_tasks: BackgroundTasks,
    session: AsyncSession = Depends(get_session),
):
    task = await session.get(Task, task_id)
    if not task:
        raise HTTPException(status_code=404, detail="Task not found")

    # Create the run record
    run = AgentRun(task_id=task_id, status="pending")
    session.add(run)
    task.status = "running"
    await session.commit()
    await session.refresh(run)

    # Kick off agent in background
    background_tasks.add_task(AgentOrchestrator().run, str(run.id))

    return run
