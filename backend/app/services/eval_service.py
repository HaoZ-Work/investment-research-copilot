"""
Prompt Eval Service — runs benchmark tasks against two prompt versions
and aggregates tool-call metrics for comparison.
"""

import asyncio
import logging
import time
from datetime import datetime
from uuid import UUID

from sqlalchemy import text
from sqlmodel import select

from app.agent.agent_orchestrator import AgentOrchestrator
from app.db.database import AsyncSessionLocal
from app.models.agent_run import AgentRun
from app.models.eval import BenchmarkTask, EvalRun, EvalRunItem
from app.models.prompt import PromptTemplate, PromptVersion
from app.models.task import Task

logger = logging.getLogger(__name__)

# Max 2 concurrent agent runs to avoid LLM rate limits
_SEMAPHORE = asyncio.Semaphore(2)
# Max time to wait for a single agent run (seconds)
_RUN_TIMEOUT = 300


async def run_eval(eval_run_id: str) -> None:
    """Background task: execute all items, then mark EvalRun completed."""
    async with AsyncSessionLocal() as session:
        eval_run = await session.get(EvalRun, UUID(eval_run_id))
        if not eval_run:
            logger.error("EvalRun %s not found", eval_run_id)
            return
        eval_run.status = "running"
        await session.commit()

        result = await session.execute(
            select(EvalRunItem).where(
                EvalRunItem.eval_run_id == UUID(eval_run_id)
            )
        )
        items = result.scalars().all()
        item_ids = [str(item.id) for item in items]

    try:
        await asyncio.gather(
            *[_run_one_item(item_id) for item_id in item_ids]
        )
        final_status = "completed"
    except Exception:
        logger.exception("EvalRun %s encountered errors", eval_run_id)
        final_status = "failed"

    async with AsyncSessionLocal() as session:
        eval_run = await session.get(EvalRun, UUID(eval_run_id))
        if eval_run:
            eval_run.status = final_status
            eval_run.completed_at = datetime.utcnow()
            await session.commit()


async def _run_one_item(item_id: str) -> None:
    """Execute one EvalRunItem: create Task+AgentRun, wait, aggregate metrics."""
    async with _SEMAPHORE:
        async with AsyncSessionLocal() as session:
            item = await session.get(EvalRunItem, UUID(item_id))
            if not item:
                return

            force_version_id: str | None

            if item.benchmark_task_id:
                # role_prompt eval: fixed benchmark input, force version as prompt
                benchmark = await session.get(
                    BenchmarkTask, item.benchmark_task_id
                )
                if not benchmark:
                    logger.error(
                        "BenchmarkTask %s not found",
                        item.benchmark_task_id,
                    )
                    return
                task = Task(
                    title=f"[Eval] {benchmark.title}",
                    description=benchmark.input_text,
                    role_profile=benchmark.role_profile,
                    status="pending",
                )
                force_version_id = str(item.prompt_version_id)
            else:
                # task_template eval: version content IS the task;
                # use the active role prompt (no override)
                version = await session.get(
                    PromptVersion, item.prompt_version_id
                )
                if not version:
                    logger.error(
                        "PromptVersion %s not found",
                        item.prompt_version_id,
                    )
                    return
                template = await session.get(
                    PromptTemplate, version.template_id
                )
                if not template:
                    logger.error(
                        "PromptTemplate for version %s not found",
                        item.prompt_version_id,
                    )
                    return
                task = Task(
                    title=f"[Eval] {template.name} · v{version.version}",
                    description=version.content,
                    role_profile=template.task_type,
                    status="pending",
                )
                force_version_id = None

            session.add(task)
            await session.flush()

            run = AgentRun(task_id=task.id, status="pending")
            session.add(run)
            await session.flush()

            item.run_id = run.id
            item.status = "running"
            await session.commit()

            run_id = str(run.id)

        # Run the agent outside the session context
        start = time.monotonic()
        try:
            await asyncio.wait_for(
                AgentOrchestrator().run(
                    run_id,
                    force_prompt_version_id=force_version_id,
                ),
                timeout=_RUN_TIMEOUT,
            )
        except asyncio.TimeoutError:
            logger.warning("EvalRunItem %s timed out", item_id)
            await _mark_item_failed(item_id, "timeout")
            return
        except Exception as exc:
            logger.exception("EvalRunItem %s agent error", item_id)
            await _mark_item_failed(item_id, str(exc))
            return

        duration = time.monotonic() - start

        # Aggregate metrics from tool_calls
        await _collect_metrics(item_id, run_id, duration)


async def _collect_metrics(
    item_id: str, run_id: str, duration: float
) -> None:
    async with AsyncSessionLocal() as session:
        item = await session.get(EvalRunItem, UUID(item_id))
        if not item:
            return

        run = await session.get(AgentRun, UUID(run_id))

        # Aggregate tool call stats
        agg = await session.execute(
            text(
                "SELECT COUNT(*) AS total, "
                "SUM(CASE WHEN status = 'completed' THEN 1 ELSE 0 END)"
                " AS succeeded "
                "FROM tool_calls WHERE run_id = :run_id"
            ),
            {"run_id": UUID(run_id)},
        )
        row = agg.fetchone()
        total = row.total if row else 0
        succeeded = row.succeeded if row else 0

        item.tool_call_count = int(total)
        item.tool_success_rate = (
            (float(succeeded) / total) if total > 0 else None
        )
        item.final_summary_length = (
            len(run.final_summary) if run and run.final_summary else 0
        )
        item.task_completed = run.status == "completed" if run else False
        item.duration_seconds = round(duration, 2)
        item.status = "completed"
        await session.commit()


async def _mark_item_failed(item_id: str, error: str) -> None:
    async with AsyncSessionLocal() as session:
        item = await session.get(EvalRunItem, UUID(item_id))
        if item:
            item.status = "failed"
            item.error = error[:500]
            await session.commit()
