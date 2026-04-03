from datetime import datetime
from typing import List
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.ext.asyncio import AsyncSession
from sqlmodel import select

from app.db.database import get_session
from app.models.agent_run import (
    AgentRun,
    ApprovalDecision,
    ApprovalRequest,
    ApprovalRequestRead,
    ToolCall,
)

router = APIRouter()


async def _finalise_approval(
    req: ApprovalRequest,
    session: AsyncSession,
) -> None:
    """Update the linked ToolCall status and resume run if all decided."""
    # Mirror decision onto the ToolCall record
    if req.tool_call_id:
        tool_call = await session.get(ToolCall, req.tool_call_id)
        if tool_call and tool_call.status == "blocked":
            tool_call.status = req.status  # "approved" | "rejected"
            session.add(tool_call)

    # Resume run when no more pending approvals remain
    still_pending = await session.execute(
        select(ApprovalRequest).where(
            ApprovalRequest.run_id == req.run_id,
            ApprovalRequest.status == "pending",
        )
    )
    if still_pending.scalars().first() is None:
        run = await session.get(AgentRun, req.run_id)
        if run and run.status == "awaiting_approval":
            run.status = "running"
            session.add(run)


@router.get("", response_model=List[ApprovalRequestRead])
async def list_approvals(
    status: str = "pending",
    session: AsyncSession = Depends(get_session),
):
    result = await session.execute(
        select(ApprovalRequest)
        .where(ApprovalRequest.status == status)
        .order_by(ApprovalRequest.created_at.desc())
    )
    return result.scalars().all()


@router.post(
    "/{approval_id}/approve", response_model=ApprovalRequestRead
)
async def approve(
    approval_id: UUID,
    body: ApprovalDecision,
    session: AsyncSession = Depends(get_session),
):
    req = await session.get(ApprovalRequest, approval_id)
    if not req:
        raise HTTPException(404, detail="Approval request not found")
    if req.status != "pending":
        raise HTTPException(400, detail=f"Request already {req.status}")

    req.status = "approved"
    req.decided_by = body.decided_by
    req.decided_at = datetime.utcnow()
    session.add(req)

    await _finalise_approval(req, session)
    await session.commit()
    await session.refresh(req)
    return req


@router.post(
    "/{approval_id}/reject", response_model=ApprovalRequestRead
)
async def reject(
    approval_id: UUID,
    body: ApprovalDecision,
    session: AsyncSession = Depends(get_session),
):
    req = await session.get(ApprovalRequest, approval_id)
    if not req:
        raise HTTPException(404, detail="Approval request not found")
    if req.status != "pending":
        raise HTTPException(400, detail=f"Request already {req.status}")

    req.status = "rejected"
    req.decided_by = body.decided_by
    req.decided_at = datetime.utcnow()
    session.add(req)

    await _finalise_approval(req, session)
    await session.commit()
    await session.refresh(req)
    return req
