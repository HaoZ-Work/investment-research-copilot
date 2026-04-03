from typing import List
from uuid import UUID
from datetime import datetime

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.ext.asyncio import AsyncSession
from sqlmodel import select

from app.db.database import get_session
from app.models.agent_run import ApprovalRequest, ApprovalRequestRead, ApprovalDecision

router = APIRouter()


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


@router.post("/{approval_id}/approve", response_model=ApprovalRequestRead)
async def approve(
    approval_id: UUID,
    body: ApprovalDecision,
    session: AsyncSession = Depends(get_session),
):
    req = await session.get(ApprovalRequest, approval_id)
    if not req:
        raise HTTPException(status_code=404, detail="Approval request not found")
    if req.status != "pending":
        raise HTTPException(status_code=400, detail=f"Request already {req.status}")

    req.status = "approved"
    req.decided_by = body.decided_by
    req.decided_at = datetime.utcnow()
    session.add(req)
    await session.commit()
    await session.refresh(req)
    return req


@router.post("/{approval_id}/reject", response_model=ApprovalRequestRead)
async def reject(
    approval_id: UUID,
    body: ApprovalDecision,
    session: AsyncSession = Depends(get_session),
):
    req = await session.get(ApprovalRequest, approval_id)
    if not req:
        raise HTTPException(status_code=404, detail="Approval request not found")
    if req.status != "pending":
        raise HTTPException(status_code=400, detail=f"Request already {req.status}")

    req.status = "rejected"
    req.decided_by = body.decided_by
    req.decided_at = datetime.utcnow()
    session.add(req)
    await session.commit()
    await session.refresh(req)
    return req
