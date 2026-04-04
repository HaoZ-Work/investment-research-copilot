from datetime import date, datetime
from typing import Any, List
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import text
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


async def _execute_approved_write(
    payload: dict[str, Any], session: AsyncSession
) -> None:
    """Execute the actual SQL for an approved write_db operation."""
    operation = payload.get("operation")

    def _to_date(v: Any) -> date:
        return date.fromisoformat(v) if isinstance(v, str) else v

    _INSERT_SQL = text(
        "INSERT INTO demo_prices (date, ticker, close, returns, pnl) "
        "VALUES (:date, :ticker, :close, :returns, :pnl) "
        "ON CONFLICT (date, ticker) DO NOTHING"
    )

    if operation == "insert":
        await session.execute(
            _INSERT_SQL,
            {
                "date": _to_date(payload["date"]),
                "ticker": payload["ticker"],
                "close": payload["close"],
                "returns": payload.get("returns", 0.0),
                "pnl": payload.get("pnl", 0.0),
            },
        )

    elif operation == "delete":
        if payload.get("before_date"):
            await session.execute(
                text(
                    "DELETE FROM demo_prices "
                    "WHERE ticker = :ticker AND date < :before_date"
                ),
                {
                    "ticker": payload["ticker"],
                    "before_date": _to_date(payload["before_date"]),
                },
            )
        else:
            await session.execute(
                text("DELETE FROM demo_prices WHERE ticker = :ticker"),
                {"ticker": payload["ticker"]},
            )

    elif operation == "update":
        updates = payload.get("updates", {})
        if not updates:
            return
        set_clauses = ", ".join(f"{col} = :{col}" for col in updates)
        params: dict[str, Any] = {
            "ticker": payload["ticker"],
            "date": _to_date(payload["date"]),
            **{k: float(v) for k, v in updates.items()},
        }
        await session.execute(
            text(
                f"UPDATE demo_prices SET {set_clauses} "
                "WHERE ticker = :ticker AND date = :date"
            ),
            params,
        )

    elif operation == "backfill":
        for row in payload.get("rows", []):
            await session.execute(
                _INSERT_SQL,
                {
                    "date": _to_date(row["date"]),
                    "ticker": row["ticker"],
                    "close": row["close"],
                    "returns": row.get("returns", 0.0),
                    "pnl": row.get("pnl", 0.0),
                },
            )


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

    # Execute the actual write when approved
    if req.status == "approved" and req.action_type == "write_db":
        await _execute_approved_write(req.payload or {}, session)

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
