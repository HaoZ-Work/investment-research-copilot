from typing import List
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.ext.asyncio import AsyncSession
from sqlmodel import select

from app.db.database import get_session
from app.models.agent_run import AgentRun, AgentRunRead, ToolCall, ToolCallRead

router = APIRouter()


@router.get("/{run_id}", response_model=AgentRunRead)
async def get_run(run_id: UUID, session: AsyncSession = Depends(get_session)):
    run = await session.get(AgentRun, run_id)
    if not run:
        raise HTTPException(status_code=404, detail="Run not found")
    return run


@router.get("/{run_id}/tool-calls", response_model=List[ToolCallRead])
async def list_tool_calls(run_id: UUID, session: AsyncSession = Depends(get_session)):
    result = await session.execute(
        select(ToolCall).where(ToolCall.run_id == run_id).order_by(ToolCall.started_at)
    )
    return result.scalars().all()
