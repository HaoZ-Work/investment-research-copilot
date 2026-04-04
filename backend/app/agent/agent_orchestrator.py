"""
Single-agent orchestration layer for V1.

Flow:
1. Load task + resolve role-based system prompt
2. Call LLM with shared tool definitions
3. Execute read tools directly, route write tools to ApprovalRequest
4. When write tools are blocked, pause until human reviews
5. After all approvals are decided, inject a human-review summary message
   so the LLM knows the outcome and can continue correctly
6. Continue until the model stops or iteration limit is reached
7. Persist final summary and terminal run/task status
"""

import asyncio
import json
import logging
from datetime import datetime
from uuid import UUID

from sqlmodel import select  # noqa: F401 — kept for future use

from app.db.database import AsyncSessionLocal
from app.models.agent_run import AgentRun, ApprovalRequest, ToolCall
from app.models.prompt import PromptVersion
from app.models.task import Task
from app.prompts import DEFAULT_ROLE_PROFILE, PromptResolution, resolve_prompt_for_role
from app.services import llm_provider
from app.tools.mcp_client import REQUIRES_APPROVAL, WriteToolError, call_tool

logger = logging.getLogger(__name__)

_MAX_ITERATIONS = 20


class AgentOrchestrator:
    async def run(
        self,
        run_id: str,
        force_prompt_version_id: str | None = None,
    ) -> None:
        async with AsyncSessionLocal() as session:
            run = await session.get(AgentRun, UUID(run_id))
            if not run:
                logger.error("Run %s not found", run_id)
                return
            task = await session.get(Task, run.task_id)
            if not task:
                logger.error("Task for run %s not found", run_id)
                return

            if force_prompt_version_id:
                version = await session.get(
                    PromptVersion, UUID(force_prompt_version_id)
                )
                if version:
                    prompt_resolution = PromptResolution(
                        role_profile=task.role_profile or DEFAULT_ROLE_PROFILE,
                        prompt_version_id=version.id,
                        system_prompt=version.content,
                    )
                else:
                    logger.warning(
                        "force_prompt_version_id %s not found, falling back",
                        force_prompt_version_id,
                    )
                    prompt_resolution = await resolve_prompt_for_role(
                        session=session, role_profile=task.role_profile
                    )
            else:
                prompt_resolution = await resolve_prompt_for_role(
                    session=session,
                    role_profile=task.role_profile,
                )

            run.prompt_version_id = prompt_resolution.prompt_version_id
            run.rendered_prompt = prompt_resolution.system_prompt
            run.status = "running"
            session.add(run)
            await session.commit()

            user_message = task.description
            system_prompt = prompt_resolution.system_prompt

        await self._agent_loop(run_id, user_message, system_prompt)

    async def _agent_loop(
        self, run_id: str, user_message: str, system_prompt: str
    ) -> None:
        messages: list[dict] = [{"role": "user", "content": user_message}]

        # Track approval IDs created in the last blocked batch so we can
        # inject a human-review summary when the run resumes.
        pending_approval_ids: list[UUID] = []
        was_awaiting = False

        for _ in range(_MAX_ITERATIONS):
            # ----------------------------------------------------------------
            # Wait for approval without consuming LLM iterations
            # ----------------------------------------------------------------
            async with AsyncSessionLocal() as session:
                run = await session.get(AgentRun, UUID(run_id))
                if not run:
                    return
                is_awaiting = run.status == "awaiting_approval"

            if is_awaiting:
                was_awaiting = True
                # Poll until approved/rejected — does NOT count against iterations
                for _ in range(120):  # max 6 minutes
                    await asyncio.sleep(3)
                    async with AsyncSessionLocal() as session:
                        run = await session.get(AgentRun, UUID(run_id))
                        if not run or run.status != "awaiting_approval":
                            break

            # ----------------------------------------------------------------
            # Just transitioned out of awaiting_approval — inject decisions
            # ----------------------------------------------------------------
            if was_awaiting and pending_approval_ids:
                summary_msg = await self._build_approval_summary(
                    pending_approval_ids
                )
                if summary_msg:
                    messages.append(
                        {"role": "user", "content": summary_msg}
                    )
                was_awaiting = False
                pending_approval_ids = []

            # ----------------------------------------------------------------
            # LLM call
            # ----------------------------------------------------------------
            try:
                response = await asyncio.to_thread(
                    llm_provider.call_llm,
                    messages,
                    system_prompt,
                )
            except Exception as exc:
                logger.exception("LLM error for run %s: %s", run_id, exc)
                await self._fail_run(run_id, str(exc))
                return

            choice = response.choices[0]
            finish_reason = choice.finish_reason
            msg = choice.message
            is_gemini = llm_provider.get_active().is_gemini

            tool_calls_raw = getattr(msg, "tool_calls", None)
            assistant_content = msg.content or ""

            if is_gemini and tool_calls_raw:
                if assistant_content.strip():
                    messages.append(
                        {"role": "assistant", "content": assistant_content}
                    )
            else:
                assistant_msg: dict = {
                    "role": "assistant",
                    "content": assistant_content,
                }
                if tool_calls_raw:
                    assistant_msg["tool_calls"] = [
                        {
                            "id": tc.id,
                            "type": "function",
                            "function": {
                                "name": tc.function.name,
                                "arguments": tc.function.arguments,
                            },
                        }
                        for tc in tool_calls_raw
                    ]
                messages.append(assistant_msg)

            if finish_reason == "stop" or not tool_calls_raw:
                summary = msg.content or ""
                if isinstance(summary, list):
                    summary = " ".join(
                        part.get("text", "")
                        if isinstance(part, dict)
                        else str(part)
                        for part in summary
                    )
                await self._complete_run(run_id, summary.strip())
                return

            # ----------------------------------------------------------------
            # Execute tool calls
            # ----------------------------------------------------------------
            tool_results = []
            approval_needed = False

            for tc in tool_calls_raw:
                tool_name = tc.function.name
                try:
                    tool_input = json.loads(tc.function.arguments)
                except (json.JSONDecodeError, TypeError):
                    tool_input = {}

                needs_approval = tool_name in REQUIRES_APPROVAL
                tool_record = await self._record_tool_call(
                    run_id, tool_name, tool_input, needs_approval
                )

                if needs_approval:
                    approval_id = await self._create_approval(
                        run_id, tool_record, tool_name, tool_input
                    )
                    pending_approval_ids.append(approval_id)
                    approval_needed = True
                    result_content = json.dumps({
                        "status": "blocked",
                        "message": (
                            f"'{tool_name}' requires human approval. "
                            "You will be notified of the decision."
                        ),
                    })
                    await self._finish_tool_call(tool_record, "blocked", None)
                else:
                    tc_status = "completed"
                    output = None
                    try:
                        output = await call_tool(tool_name, tool_input)
                        output = json.loads(json.dumps(output, default=str))
                        result_content = json.dumps(output)
                    except WriteToolError as wte:
                        approval_id = await self._create_approval(
                            run_id,
                            tool_record,
                            wte.action_type,
                            wte.payload,
                        )
                        pending_approval_ids.append(approval_id)
                        approval_needed = True
                        result_content = json.dumps({
                            "status": "blocked",
                            "message": (
                                f"Approval required for {wte.action_type}. "
                                "You will be notified of the decision."
                            ),
                        })
                        tc_status = "blocked"
                    except Exception as exc:
                        output = {"error": str(exc)}
                        result_content = json.dumps(output)
                        tc_status = "failed"

                    try:
                        await self._finish_tool_call(
                            tool_record, tc_status, output
                        )
                    except Exception:
                        pass

                tool_results.append({
                    "role": "tool",
                    "tool_call_id": tc.id,
                    "name": tool_name,
                    "content": result_content,
                })

            if approval_needed:
                await self._set_status(run_id, "awaiting_approval")

            if is_gemini:
                parts = "\n\n".join(
                    f"Tool `{r.get('name', 'tool')}` returned:\n{r['content']}"
                    for r in tool_results
                )
                messages.append({"role": "user", "content": parts})
            else:
                messages.extend(tool_results)

        await self._fail_run(
            run_id, "Agent reached maximum iteration limit."
        )

    # ----------------------------------------------------------------
    # Approval summary injection
    # ----------------------------------------------------------------

    async def _build_approval_summary(
        self, approval_ids: list[UUID]
    ) -> str:
        """Build a user message summarising human approval decisions."""
        lines: list[str] = [
            "Human review is complete. Here are the decisions:"
        ]
        async with AsyncSessionLocal() as session:
            for aid in approval_ids:
                req = await session.get(ApprovalRequest, aid)
                if req is None:
                    continue
                verb = (
                    "APPROVED" if req.status == "approved" else "REJECTED"
                )
                payload_str = json.dumps(req.payload, default=str)
                lines.append(f"- {req.action_type} {payload_str}: {verb}")

        lines.append(
            "For APPROVED operations: report the intended outcome to the "
            "user and summarise the task. "
            "For REJECTED operations: acknowledge and do not retry."
        )
        return "\n".join(lines)

    # ----------------------------------------------------------------
    # DB helpers
    # ----------------------------------------------------------------

    async def _record_tool_call(
        self,
        run_id: str,
        tool_name: str,
        tool_input: dict,
        requires_approval: bool,
    ) -> ToolCall:
        async with AsyncSessionLocal() as session:
            tool_call = ToolCall(
                run_id=UUID(run_id),
                tool_name=tool_name,
                input=tool_input,
                status="running",
                requires_approval=requires_approval,
            )
            session.add(tool_call)
            await session.commit()
            await session.refresh(tool_call)
            return tool_call

    async def _finish_tool_call(
        self, tool_call: ToolCall, status: str, output: object
    ) -> None:
        if output is not None:
            output = json.loads(json.dumps(output, default=str))
        async with AsyncSessionLocal() as session:
            record = await session.get(ToolCall, tool_call.id)
            if record:
                record.status = status
                record.output = output
                record.ended_at = datetime.utcnow()
                session.add(record)
                await session.commit()

    async def _create_approval(
        self,
        run_id: str,
        tool_call: ToolCall,
        action_type: str,
        payload: dict,
    ) -> UUID:
        """Create an ApprovalRequest and return its UUID."""
        async with AsyncSessionLocal() as session:
            request = ApprovalRequest(
                run_id=UUID(run_id),
                tool_call_id=tool_call.id,
                action_type=action_type,
                payload=payload,
                status="pending",
            )
            session.add(request)
            await session.commit()
            await session.refresh(request)
            return request.id

    async def _set_status(self, run_id: str, status: str) -> None:
        async with AsyncSessionLocal() as session:
            run = await session.get(AgentRun, UUID(run_id))
            if run:
                run.status = status
                session.add(run)
                await session.commit()

    async def _complete_run(self, run_id: str, summary: str) -> None:
        async with AsyncSessionLocal() as session:
            run = await session.get(AgentRun, UUID(run_id))
            if run:
                run.status = "completed"
                run.final_summary = summary
                run.completed_at = datetime.utcnow()
                session.add(run)
                task = await session.get(Task, run.task_id)
                if task:
                    task.status = "completed"
                    session.add(task)
                await session.commit()

    async def _fail_run(self, run_id: str, error: str) -> None:
        async with AsyncSessionLocal() as session:
            run = await session.get(AgentRun, UUID(run_id))
            if run:
                run.status = "failed"
                run.final_summary = f"Error: {error}"
                run.completed_at = datetime.utcnow()
                session.add(run)
                task = await session.get(Task, run.task_id)
                if task:
                    task.status = "failed"
                    session.add(task)
                await session.commit()
