"""
Integration tests for AgentOrchestrator._agent_loop.

Mocking strategy:
- app.agent.agent_orchestrator.AsyncSessionLocal → test session_factory
- app.agent.agent_orchestrator.asyncio.sleep  → instant (lambda: sleep(0))
- app.agent.agent_orchestrator.llm_provider.get_active → fake ProviderConfig
- app.services.llm_provider.call_llm → sync mock returning controlled responses

The test DB is the in-memory SQLite from conftest.
"""

import asyncio
import json
from types import SimpleNamespace
from uuid import UUID

import pytest
import pytest_asyncio

from app.agent.agent_orchestrator import AgentOrchestrator
from app.models.agent_run import AgentRun, ApprovalRequest, ToolCall
from app.models.task import Task


# ---------------------------------------------------------------------------
# Fake LLM response builders
# ---------------------------------------------------------------------------

def _stop_response(content: str = "Task complete."):
    """LLM response that ends the loop immediately."""
    msg = SimpleNamespace(content=content, tool_calls=None)
    choice = SimpleNamespace(finish_reason="stop", message=msg)
    return SimpleNamespace(choices=[choice])


def _tool_response(tool_name: str, args: dict, call_id: str = "tc-001"):
    """LLM response with one tool call."""
    fn = SimpleNamespace(
        name=tool_name,
        arguments=json.dumps(args),
    )
    tc = SimpleNamespace(id=call_id, function=fn)
    msg = SimpleNamespace(content="", tool_calls=[tc])
    choice = SimpleNamespace(finish_reason="tool_calls", message=msg)
    return SimpleNamespace(choices=[choice])


# ---------------------------------------------------------------------------
# Shared fixture: patch the orchestrator's external dependencies
# ---------------------------------------------------------------------------

@pytest_asyncio.fixture
async def patched_env(session_factory, monkeypatch):
    """
    Returns a helper dict with:
      - set_llm_mock(fn): replace call_llm with a sync callable
    All DB calls inside the orchestrator use the test session_factory.
    """
    # 1. Redirect AsyncSessionLocal to test DB
    monkeypatch.setattr(
        "app.agent.agent_orchestrator.AsyncSessionLocal", session_factory
    )

    # 2. Make asyncio.sleep instant so approval-wait loops don't stall
    async def _fast_sleep(_n):
        await asyncio.sleep(0)

    monkeypatch.setattr(
        "app.agent.agent_orchestrator.asyncio",
        SimpleNamespace(
            sleep=_fast_sleep,
            to_thread=asyncio.to_thread,  # keep real to_thread
        ),
    )

    # 3. Stub get_active so providers file is never loaded
    fake_provider = SimpleNamespace(is_gemini=False)
    monkeypatch.setattr(
        "app.agent.agent_orchestrator.llm_provider.get_active",
        lambda: fake_provider,
    )

    # Mutable holder so individual tests can swap the LLM mock
    holder: dict = {"call_llm": lambda msgs, sys, **kw: _stop_response()}

    def _call_llm_wrapper(msgs, sys, **kw):
        return holder["call_llm"](msgs, sys, **kw)

    monkeypatch.setattr(
        "app.services.llm_provider.call_llm", _call_llm_wrapper
    )

    def set_llm_mock(fn):
        holder["call_llm"] = fn

    return {"set_llm_mock": set_llm_mock, "session_factory": session_factory}


# ---------------------------------------------------------------------------
# Helper: seed a Task + AgentRun in the test DB
# ---------------------------------------------------------------------------

async def _seed_run(session_factory) -> tuple[str, str]:
    """Insert a Task and AgentRun; return (task_id, run_id) as strings."""
    async with session_factory() as session:
        task = Task(
            title="Test task",
            description="Analyse AAPL performance",
            status="pending",
        )
        session.add(task)
        await session.flush()

        run = AgentRun(task_id=task.id, status="pending")
        session.add(run)
        await session.commit()
        await session.refresh(run)
        return str(task.id), str(run.id)


# ---------------------------------------------------------------------------
# Test 1: simple stop — LLM returns finish_reason=stop immediately
# ---------------------------------------------------------------------------

@pytest.mark.asyncio
async def test_agent_loop_simple_stop_completes_run(patched_env):
    sf = patched_env["session_factory"]
    patched_env["set_llm_mock"](lambda msgs, sys, **kw: _stop_response("Done!"))

    _, run_id = await _seed_run(sf)
    await AgentOrchestrator().run(run_id)

    async with sf() as session:
        run = await session.get(AgentRun, UUID(run_id))
    assert run.status == "completed"
    assert run.final_summary == "Done!"


@pytest.mark.asyncio
async def test_agent_loop_completes_task_status(patched_env):
    sf = patched_env["session_factory"]
    task_id, run_id = await _seed_run(sf)
    await AgentOrchestrator().run(run_id)

    async with sf() as session:
        task = await session.get(Task, UUID(task_id))
    assert task.status == "completed"


# ---------------------------------------------------------------------------
# Test 2: LLM error → run marked failed
# ---------------------------------------------------------------------------

@pytest.mark.asyncio
async def test_agent_loop_llm_error_fails_run(patched_env):
    sf = patched_env["session_factory"]

    def boom(msgs, sys, **kw):
        raise RuntimeError("LLM provider unavailable")

    patched_env["set_llm_mock"](boom)

    _, run_id = await _seed_run(sf)
    await AgentOrchestrator().run(run_id)

    async with sf() as session:
        run = await session.get(AgentRun, UUID(run_id))
    assert run.status == "failed"
    assert "LLM provider unavailable" in (run.final_summary or "")


# ---------------------------------------------------------------------------
# Test 3: read tool call — executes directly, no approval created
# ---------------------------------------------------------------------------

@pytest.mark.asyncio
async def test_agent_loop_read_tool_executes_directly(patched_env, monkeypatch):
    sf = patched_env["session_factory"]

    call_count = {"n": 0}

    def llm_side_effect(msgs, sys, **kw):
        call_count["n"] += 1
        if call_count["n"] == 1:
            return _tool_response("list_tables", {})
        return _stop_response("Listed tables.")

    patched_env["set_llm_mock"](llm_side_effect)

    # Patch call_tool so it doesn't hit real DB
    async def fake_call_tool(tool_name, tool_input):
        return {"tables": ["demo_prices"], "count": 1}

    monkeypatch.setattr(
        "app.agent.agent_orchestrator.call_tool", fake_call_tool
    )

    _, run_id = await _seed_run(sf)
    await AgentOrchestrator().run(run_id)

    async with sf() as session:
        run = await session.get(AgentRun, UUID(run_id))
        from sqlmodel import select
        tcs = (await session.execute(
            select(ToolCall).where(ToolCall.run_id == UUID(run_id))
        )).scalars().all()
        approvals = (await session.execute(
            select(ApprovalRequest).where(
                ApprovalRequest.run_id == UUID(run_id)
            )
        )).scalars().all()

    assert run.status == "completed"
    assert len(tcs) == 1
    assert tcs[0].status == "completed"
    assert len(approvals) == 0  # no approval for read tool


# ---------------------------------------------------------------------------
# Test 4: write tool → approval created, run pauses then resumes
# ---------------------------------------------------------------------------

@pytest.mark.asyncio
async def test_agent_loop_write_tool_creates_approval_and_completes(
    patched_env,
):
    sf = patched_env["session_factory"]
    call_count = {"n": 0}

    def llm_side_effect(msgs, sys, **kw):
        call_count["n"] += 1
        if call_count["n"] == 1:
            # Ask to write code — this triggers WriteToolError → approval
            return _tool_response(
                "write_code",
                {"file_path": "report.py", "content": "# report"},
            )
        # After approval decision injected, LLM wraps up
        return _stop_response("Code write approved. Task done.")

    patched_env["set_llm_mock"](llm_side_effect)

    _, run_id = await _seed_run(sf)

    # Run the orchestrator in the background so we can simulate the approval
    orchestrator_task = asyncio.create_task(
        AgentOrchestrator().run(run_id)
    )

    # Poll until run reaches awaiting_approval (at most 3 seconds)
    for _ in range(60):
        await asyncio.sleep(0)
        async with sf() as session:
            run = await session.get(AgentRun, UUID(run_id))
        if run and run.status == "awaiting_approval":
            break

    assert run.status == "awaiting_approval", (
        f"Run never reached awaiting_approval, got: {run.status}"
    )

    # Simulate human approval: flip approval + run status directly in DB
    async with sf() as session:
        from sqlmodel import select
        approval = (await session.execute(
            select(ApprovalRequest).where(
                ApprovalRequest.run_id == UUID(run_id),
                ApprovalRequest.status == "pending",
            )
        )).scalars().first()
        assert approval is not None
        approval.status = "approved"
        approval.decided_by = "test_reviewer"

        run_obj = await session.get(AgentRun, UUID(run_id))
        run_obj.status = "running"
        session.add(approval)
        session.add(run_obj)
        await session.commit()

    # Wait for orchestrator to finish
    await asyncio.wait_for(orchestrator_task, timeout=10.0)

    async with sf() as session:
        run = await session.get(AgentRun, UUID(run_id))
        tc = (await session.execute(
            select(ToolCall).where(ToolCall.run_id == UUID(run_id))
        )).scalars().first()

    assert run.status == "completed"
    assert "approved" in (run.final_summary or "").lower() or run.final_summary
    assert tc is not None


# ---------------------------------------------------------------------------
# Test 5: iteration limit → run marked failed (not completed)
# ---------------------------------------------------------------------------

@pytest.mark.asyncio
async def test_agent_loop_iteration_limit_fails_run(patched_env, monkeypatch):
    sf = patched_env["session_factory"]

    # Always return a tool call so the loop never stops naturally
    call_count = {"n": 0}

    def infinite_tool(msgs, sys, **kw):
        call_count["n"] += 1
        return _tool_response("list_tables", {}, call_id=f"tc-{call_count['n']}")

    patched_env["set_llm_mock"](infinite_tool)

    async def fake_call_tool(tool_name, tool_input):
        return {"tables": [], "count": 0}

    monkeypatch.setattr(
        "app.agent.agent_orchestrator.call_tool", fake_call_tool
    )

    _, run_id = await _seed_run(sf)
    await AgentOrchestrator().run(run_id)

    async with sf() as session:
        run = await session.get(AgentRun, UUID(run_id))

    assert run.status == "failed"
    assert "maximum iteration limit" in (run.final_summary or "")
