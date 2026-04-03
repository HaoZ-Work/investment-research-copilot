import pytest
from uuid import uuid4
from httpx import AsyncClient
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.agent_run import AgentRun, ApprovalRequest
from app.models.task import Task


async def _seed_approval(session: AsyncSession) -> tuple[str, str]:
    """Create a task, run, and approval request. Returns (run_id, approval_id)."""
    task = Task(title="T", description="D", status="running")
    session.add(task)
    await session.flush()

    run = AgentRun(task_id=task.id, status="awaiting_approval")
    session.add(run)
    await session.flush()

    approval = ApprovalRequest(
        run_id=run.id,
        action_type="write_code",
        payload={"file_path": "main.py", "content": "print('hello')"},
        status="pending",
    )
    session.add(approval)
    await session.commit()
    return str(run.id), str(approval.id)


@pytest.mark.asyncio
async def test_list_pending_approvals(client: AsyncClient, session: AsyncSession):
    _, approval_id = await _seed_approval(session)

    resp = await client.get("/approvals?status=pending")
    assert resp.status_code == 200
    ids = [a["id"] for a in resp.json()]
    assert approval_id in ids


@pytest.mark.asyncio
async def test_approve_request(client: AsyncClient, session: AsyncSession):
    _, approval_id = await _seed_approval(session)

    resp = await client.post(f"/approvals/{approval_id}/approve", json={"decided_by": "test_user"})
    assert resp.status_code == 200
    assert resp.json()["status"] == "approved"
    assert resp.json()["decided_by"] == "test_user"


@pytest.mark.asyncio
async def test_reject_request(client: AsyncClient, session: AsyncSession):
    _, approval_id = await _seed_approval(session)

    resp = await client.post(f"/approvals/{approval_id}/reject", json={"decided_by": "test_user"})
    assert resp.status_code == 200
    assert resp.json()["status"] == "rejected"


@pytest.mark.asyncio
async def test_cannot_approve_twice(client: AsyncClient, session: AsyncSession):
    _, approval_id = await _seed_approval(session)

    await client.post(f"/approvals/{approval_id}/approve", json={"decided_by": "u"})
    resp = await client.post(f"/approvals/{approval_id}/approve", json={"decided_by": "u"})
    assert resp.status_code == 400


@pytest.mark.asyncio
async def test_write_tool_blocked_without_approval():
    """Ensure write tools raise WriteToolError instead of executing."""
    from app.services.mcp_client import write_code, WriteToolError

    with pytest.raises(WriteToolError) as exc_info:
        await write_code(file_path="test.py", content="x = 1")
    assert exc_info.value.action_type == "write_code"
