"""
V1 Agent Orchestrator — litellm tool_use loop (OpenAI-compatible format).
Supports Claude, GPT, and Gemini via the active LLM provider.

Flow:
1. Load active prompt version from DB
2. Call LLM via litellm with tool definitions
3. For each tool_call in response:
   - Write tools → create ApprovalRequest, set run to awaiting_approval
   - Read tools → execute, record ToolCall, inject result
4. Continue until finish_reason == "stop"
5. Persist final_summary, mark run completed
"""

import asyncio
import json
import logging
from datetime import datetime
from uuid import UUID

from sqlmodel import select

from app.db.database import AsyncSessionLocal
from app.models.agent_run import AgentRun, ApprovalRequest, ToolCall
from app.models.prompt import PromptVersion
from app.models.task import Task
from app.services import llm_provider
from app.services.mcp_client import WriteToolError, call_tool, REQUIRES_APPROVAL

logger = logging.getLogger(__name__)

DEFAULT_SYSTEM_PROMPT = """You are an Investment Research Copilot AI assistant.

Your job is to help users with investment research, data analysis, and platform operations.

## Workflow
1. Retrieve relevant documentation/SOPs with retrieve_docs
2. Query financial data with query_db (SELECT only on demo_prices table)
   - If query_db returns 0 rows for a requested ticker/date range, call fetch_market_data to pull recent market data from Yahoo Finance.
3. Check platform status with check_github_status / check_k8s_status when relevant
4. Propose write operations (write_code, create_pr, trigger_deploy) when needed — these require human approval
5. End with a clear summary of findings, data insights, and any pending approvals

## Rules
- SQL must be SELECT only — never INSERT, UPDATE, DELETE
- Always explain what each tool call is doing
- Keep responses professional and focused on investment research"""


class AgentOrchestrator:
    async def run(self, run_id: str) -> None:
        async with AsyncSessionLocal() as session:
            run = await session.get(AgentRun, UUID(run_id))
            if not run:
                logger.error("Run %s not found", run_id)
                return
            task = await session.get(Task, run.task_id)
            if not task:
                logger.error("Task for run %s not found", run_id)
                return

            result = await session.execute(
                select(PromptVersion).where(PromptVersion.is_active).limit(1)
            )
            active_version = result.scalars().first()

            system_prompt = active_version.content if active_version else DEFAULT_SYSTEM_PROMPT
            run.prompt_version_id = active_version.id if active_version else None
            run.rendered_prompt = system_prompt
            run.status = "running"
            session.add(run)
            await session.commit()

        await self._agent_loop(run_id, task.description, system_prompt)

    async def _agent_loop(
        self, run_id: str, user_message: str, system_prompt: str
    ) -> None:
        # OpenAI-format message history (no system — passed separately to litellm)
        messages: list[dict] = [{"role": "user", "content": user_message}]

        for _ in range(10):
            async with AsyncSessionLocal() as session:
                run = await session.get(AgentRun, UUID(run_id))
                if run and run.status == "awaiting_approval":
                    await asyncio.sleep(3)
                    continue

            try:
                response = await asyncio.to_thread(
                    llm_provider.call_llm, messages, system_prompt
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
                # Gemini via litellm rejects assistant turns that contain tool_calls with empty
                # text content. Preserve any natural-language content, but omit the tool-call
                # assistant message itself and inject tool outputs as a user turn below.
                if assistant_content.strip():
                    messages.append({"role": "assistant", "content": assistant_content})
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
                        p.get("text", "") if isinstance(p, dict) else str(p)
                        for p in summary
                    )
                await self._complete_run(run_id, summary.strip())
                return

            # Process tool calls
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
                    await self._create_approval(run_id, tool_record, tool_name, tool_input)
                    approval_needed = True
                    result_content = json.dumps({
                        "status": "blocked",
                        "message": f"'{tool_name}' requires human approval.",
                    })
                    await self._finish_tool_call(tool_record, "blocked", None)
                else:
                    tc_status = "completed"
                    try:
                        output = await call_tool(tool_name, tool_input)
                        # Serialize via JSON round-trip so dates/UUIDs become strings
                        output = json.loads(json.dumps(output, default=str))
                        result_content = json.dumps(output)
                    except WriteToolError as wte:
                        await self._create_approval(
                            run_id, tool_record, wte.action_type, wte.payload
                        )
                        approval_needed = True
                        result_content = json.dumps({
                            "status": "blocked",
                            "message": f"Approval required for {wte.action_type}",
                        })
                        tc_status = "blocked"
                        output = None
                    except Exception as exc:
                        output = {"error": str(exc)}
                        result_content = json.dumps(output)
                        tc_status = "failed"

                    # DB persistence is best-effort — never overwrite result_content
                    try:
                        await self._finish_tool_call(tool_record, tc_status, output)
                    except Exception:
                        pass

                tool_results.append({
                    "role": "tool",
                    "tool_call_id": tc.id,
                    "name": tool_name,   # required by Gemini
                    "content": result_content,
                })

            if approval_needed:
                await self._set_status(run_id, "awaiting_approval")

            # Gemini doesn't support tool-role multi-turn via litellm proxy;
            # inject results as a single user message instead.
            if is_gemini:
                parts = "\n\n".join(
                    f"Tool `{r.get('name', 'tool')}` returned:\n{r['content']}"
                    for r in tool_results
                )
                messages.append({"role": "user", "content": parts})
            else:
                messages.extend(tool_results)

        await self._complete_run(run_id, "Agent reached maximum iteration limit.")

    # --- DB helpers ---

    async def _record_tool_call(
        self, run_id: str, tool_name: str, tool_input: dict, requires_approval: bool
    ) -> ToolCall:
        async with AsyncSessionLocal() as session:
            tc = ToolCall(
                run_id=UUID(run_id),
                tool_name=tool_name,
                input=tool_input,
                status="running",
                requires_approval=requires_approval,
            )
            session.add(tc)
            await session.commit()
            await session.refresh(tc)
            return tc

    async def _finish_tool_call(self, tc: ToolCall, status: str, output) -> None:
        # Round-trip through JSON to ensure asyncpg JSONB compatibility
        if output is not None:
            output = json.loads(json.dumps(output, default=str))
        async with AsyncSessionLocal() as session:
            record = await session.get(ToolCall, tc.id)
            if record:
                record.status = status
                record.output = output
                record.ended_at = datetime.utcnow()
                session.add(record)
                await session.commit()

    async def _create_approval(
        self, run_id: str, tc: ToolCall, action_type: str, payload: dict
    ) -> None:
        async with AsyncSessionLocal() as session:
            req = ApprovalRequest(
                run_id=UUID(run_id),
                tool_call_id=tc.id,
                action_type=action_type,
                payload=payload,
                status="pending",
            )
            session.add(req)
            await session.commit()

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
