import pytest
from uuid import uuid4
from httpx import AsyncClient
from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.agent_run import AgentRun, ApprovalRequest, ToolCall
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


# ---------------------------------------------------------------------------
# Helpers for approval-resume state machine tests
# ---------------------------------------------------------------------------

async def _seed_approval_with_tool_call(
    session: AsyncSession,
) -> tuple[str, str, str]:
    """
    Create task + run (awaiting_approval) + blocked ToolCall + pending
    ApprovalRequest linked to that ToolCall.
    Returns (run_id, approval_id, tool_call_id) as strings.
    """
    task = Task(title="Write test", description="D", status="running")
    session.add(task)
    await session.flush()

    run = AgentRun(task_id=task.id, status="awaiting_approval")
    session.add(run)
    await session.flush()

    tc = ToolCall(
        run_id=run.id,
        tool_name="write_code",
        input={"file_path": "report.py", "content": "pass"},
        status="blocked",
        requires_approval=True,
    )
    session.add(tc)
    await session.flush()

    approval = ApprovalRequest(
        run_id=run.id,
        tool_call_id=tc.id,
        action_type="write_code",
        payload={"file_path": "report.py", "content": "pass"},
        status="pending",
    )
    session.add(approval)
    await session.commit()
    return str(run.id), str(approval.id), str(tc.id)


# ---------------------------------------------------------------------------
# Approval resume state-machine tests
# ---------------------------------------------------------------------------

@pytest.mark.asyncio
async def test_approve_flips_tool_call_to_approved(
    client: AsyncClient, session: AsyncSession
):
    """After approval, the linked ToolCall status changes blocked → approved."""
    run_id, approval_id, tool_call_id = await _seed_approval_with_tool_call(
        session
    )

    resp = await client.post(
        f"/approvals/{approval_id}/approve", json={"decided_by": "reviewer"}
    )
    assert resp.status_code == 200

    # Fetch tool calls for this run
    tc_resp = await client.get(f"/runs/{run_id}/tool-calls")
    assert tc_resp.status_code == 200
    tool_calls = tc_resp.json()
    matched = [tc for tc in tool_calls if tc["id"] == tool_call_id]
    assert len(matched) == 1
    assert matched[0]["status"] == "approved"


@pytest.mark.asyncio
async def test_reject_flips_tool_call_to_rejected(
    client: AsyncClient, session: AsyncSession
):
    """After rejection, the linked ToolCall status changes blocked → rejected."""
    run_id, approval_id, tool_call_id = await _seed_approval_with_tool_call(
        session
    )

    resp = await client.post(
        f"/approvals/{approval_id}/reject", json={"decided_by": "reviewer"}
    )
    assert resp.status_code == 200

    tc_resp = await client.get(f"/runs/{run_id}/tool-calls")
    tool_calls = tc_resp.json()
    matched = [tc for tc in tool_calls if tc["id"] == tool_call_id]
    assert matched[0]["status"] == "rejected"


@pytest.mark.asyncio
async def test_approve_last_pending_resumes_run(
    client: AsyncClient, session: AsyncSession
):
    """Approving the only pending approval flips run status to running."""
    run_id, approval_id, _ = await _seed_approval_with_tool_call(session)

    await client.post(
        f"/approvals/{approval_id}/approve", json={"decided_by": "reviewer"}
    )

    run_resp = await client.get(f"/runs/{run_id}")
    assert run_resp.status_code == 200
    assert run_resp.json()["status"] == "running"


@pytest.mark.asyncio
async def test_approve_with_remaining_pending_does_not_resume_run(
    client: AsyncClient, session: AsyncSession
):
    """Run stays awaiting_approval when a second approval is still pending."""
    task = Task(title="Two writes", description="D", status="running")
    session.add(task)
    await session.flush()

    run = AgentRun(task_id=task.id, status="awaiting_approval")
    session.add(run)
    await session.flush()

    # First tool call + approval
    tc1 = ToolCall(run_id=run.id, tool_name="write_code",
                   input={}, status="blocked", requires_approval=True)
    session.add(tc1)
    await session.flush()
    ap1 = ApprovalRequest(
        run_id=run.id, tool_call_id=tc1.id,
        action_type="write_code", payload={}, status="pending",
    )
    session.add(ap1)

    # Second tool call + approval
    tc2 = ToolCall(run_id=run.id, tool_name="create_pr",
                   input={}, status="blocked", requires_approval=True)
    session.add(tc2)
    await session.flush()
    ap2 = ApprovalRequest(
        run_id=run.id, tool_call_id=tc2.id,
        action_type="create_pr", payload={}, status="pending",
    )
    session.add(ap2)
    await session.commit()

    # Approve only the first
    await client.post(
        f"/approvals/{ap1.id}/approve", json={"decided_by": "reviewer"}
    )

    run_resp = await client.get(f"/runs/{run.id}")
    # Second approval still pending — run must NOT be resumed yet
    assert run_resp.json()["status"] == "awaiting_approval"
