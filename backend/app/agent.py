"""Agent state machine with race-safe approve/stop handling."""

from __future__ import annotations

import asyncio
from datetime import datetime
from enum import Enum
from typing import Any

from fastapi import WebSocket
from sqlalchemy.ext.asyncio import AsyncSession

from .llm import LLMClient
from .models import Task, TaskEvent, TaskStatus
from .schemas import AgentDraftMessage, AgentFinalMessage, AgentStatusMessage
from .utils.logging import get_logger

logger = get_logger(__name__)


class AgentPhase(str, Enum):
    """Internal phases the agent moves through during a single run."""

    searching_vendors = "searching_vendors"
    analyzing_pricing = "analyzing_pricing"
    drafting = "drafting"
    self_review = "self_review"
    waiting_approval = "waiting_approval"
    executing = "executing"
    completed = "completed"
    cancelled = "cancelled"
    error = "error"


# Maps agent phase -> the literal string emitted on the wire.
_PHASE_WIRE_MAP: dict[AgentPhase, str] = {
    AgentPhase.searching_vendors: "searching_vendors",
    AgentPhase.analyzing_pricing: "analyzing_pricing",
    AgentPhase.drafting: "drafting",
    AgentPhase.self_review: "self_review",
    AgentPhase.waiting_approval: "waiting_approval",
    AgentPhase.executing: "executing",
    AgentPhase.completed: "success",
    AgentPhase.cancelled: "cancelled",
    AgentPhase.error: "error",
}


class AgentSession:
    """Owns the lifecycle of a single agent run for one Task + WebSocket pair."""

    def __init__(
        self,
        task: Task,
        websocket: WebSocket,
        llm: LLMClient,
        db: AsyncSession,
    ) -> None:
        self.task = task
        self.websocket = websocket
        self.llm = llm
        self.db = db

        self.phase: AgentPhase = AgentPhase.searching_vendors
        self._cancelled: bool = False
        self._approved: bool = False
        self._started: bool = False
        self._lock = asyncio.Lock()
        self._approval_event = asyncio.Event()

    # ------------------------------------------------------------------
    # Persistence helpers
    # ------------------------------------------------------------------

    async def _persist_task(self) -> None:
        # `self.task` is already attached to the session (loaded via `db.get`
        # in the WebSocket handler), so the SQLAlchemy identity map will
        # automatically detect dirty fields. Calling `add()` again during a
        # flush triggers a noisy SAWarning, so we just commit + refresh.
        self.task.updated_at = datetime.utcnow()
        await self.db.commit()
        await self.db.refresh(self.task)

    async def _add_event(
        self,
        event_type: str,
        payload: dict[str, Any] | None = None,
    ) -> None:
        event = TaskEvent(
            task_id=self.task.id,
            event_type=event_type,
            payload=payload,
        )
        self.db.add(event)
        await self.db.commit()

    async def _safe_send_json(self, data: dict[str, Any]) -> None:
        """Send JSON over the WebSocket, swallowing errors after disconnect."""

        try:
            await self.websocket.send_json(data)
        except Exception as exc:  # noqa: BLE001 - WebSocket lifecycle
            logger.debug("WebSocket send failed (%s); client likely disconnected.", exc)

    async def send_status(self, phase: AgentPhase, message: str) -> None:
        """Update phase, persist an event, and notify the client."""

        self.phase = phase
        wire_phase = _PHASE_WIRE_MAP[phase]
        await self._add_event(
            "status_update",
            {"phase": wire_phase, "message": message},
        )
        msg = AgentStatusMessage(
            task_id=self.task.id,
            phase=wire_phase,  # type: ignore[arg-type]
            message=message,
            ts=datetime.utcnow(),
        )
        await self._safe_send_json(msg.model_dump(mode="json"))

    # ------------------------------------------------------------------
    # Public API
    # ------------------------------------------------------------------

    async def start(self, description: str) -> None:
        """Idempotently start the agent run for this session."""

        async with self._lock:
            if self._started:
                logger.info("Agent already started for task %s; ignoring init.", self.task.id)
                return
            self._started = True

        await self.run(description)

    async def approve(self) -> None:
        """Approve a draft if (and only if) the agent is awaiting approval."""

        async with self._lock:
            if self._cancelled:
                return
            if self.phase != AgentPhase.waiting_approval:
                logger.info(
                    "Approve received in phase=%s; ignoring (task=%s)",
                    self.phase,
                    self.task.id,
                )
                return
            if self._approved:
                return
            self._approved = True
            await self._add_event("user_approved", {})
        self._approval_event.set()

    async def cancel(self) -> None:
        """Cancel the run. Race-safe vs. approve/complete transitions."""

        async with self._lock:
            if self._cancelled:
                return
            self._cancelled = True

            # If the run already finished successfully, do not overwrite.
            if self.task.status not in (TaskStatus.success, TaskStatus.error):
                self.task.status = TaskStatus.cancelled
                await self._persist_task()
                await self._add_event("user_stopped", {})
            else:
                await self._add_event(
                    "user_stopped_after_terminal",
                    {"final_status": self.task.status.value},
                )
        self._approval_event.set()

    # ------------------------------------------------------------------
    # Internal state transitions
    # ------------------------------------------------------------------

    async def _check_cancelled(self) -> bool:
        async with self._lock:
            return self._cancelled

    async def _wait_for_approval_or_cancel(self) -> None:
        """Block until either ``approve`` or ``cancel`` is signaled."""

        await self._approval_event.wait()

    # ------------------------------------------------------------------
    # Main execution
    # ------------------------------------------------------------------

    async def run(self, description: str) -> None:
        """Drive the task through every phase. Always reaches a terminal state."""

        try:
            self.task.status = TaskStatus.running
            await self._persist_task()
            await self._add_event("run_started", {"description_preview": description[:300]})

            initial_draft = ""
            final_draft = ""

            # Phase 1: searching vendors
            if await self._check_cancelled():
                await self._handle_cancelled()
                return
            await self.send_status(
                AgentPhase.searching_vendors,
                "Searching for vendors...",
            )
            await asyncio.sleep(0.4)

            # Phase 2: analyzing pricing
            if await self._check_cancelled():
                await self._handle_cancelled()
                return
            await self.send_status(
                AgentPhase.analyzing_pricing,
                "Analyzing pricing and offers...",
            )
            await asyncio.sleep(0.4)

            # Phase 3: drafting
            if await self._check_cancelled():
                await self._handle_cancelled()
                return
            await self.send_status(
                AgentPhase.drafting,
                "Drafting outreach message...",
            )
            initial_draft = await self.llm.generate_draft(description)

            # Phase 4: self review
            if await self._check_cancelled():
                await self._handle_cancelled()
                return
            await self.send_status(
                AgentPhase.self_review,
                "Self-reviewing draft tone and clarity...",
            )
            final_draft = await self.llm.self_review(initial_draft, description)

            if await self._check_cancelled():
                await self._handle_cancelled()
                return

            await self._add_event(
                "draft_generated",
                {"draft_preview": final_draft[:300]},
            )

            # Transition to waiting_approval atomically.
            async with self._lock:
                self.task.status = TaskStatus.waiting_approval
                await self._persist_task()
                self.phase = AgentPhase.waiting_approval

            # Notify the client that we are now awaiting approval.
            await self._add_event(
                "status_update",
                {
                    "phase": _PHASE_WIRE_MAP[AgentPhase.waiting_approval],
                    "message": "Awaiting your approval to send.",
                },
            )
            await self._safe_send_json(
                AgentStatusMessage(
                    task_id=self.task.id,
                    phase=_PHASE_WIRE_MAP[AgentPhase.waiting_approval],  # type: ignore[arg-type]
                    message="Awaiting your approval to send.",
                    ts=datetime.utcnow(),
                ).model_dump(mode="json")
            )
            await self._safe_send_json(
                AgentDraftMessage(
                    task_id=self.task.id,
                    draft_text=final_draft,
                    ts=datetime.utcnow(),
                ).model_dump(mode="json")
            )

            # Consent gate: wait for approve OR cancel.
            await self._wait_for_approval_or_cancel()

            async with self._lock:
                if self._cancelled:
                    await self._emit_final("cancelled", "Task cancelled by user.")
                    self.phase = AgentPhase.cancelled
                    return

                if not self._approved:
                    # Defensive: should not happen, but treat as cancelled.
                    self._cancelled = True
                    await self._emit_final("cancelled", "Task cancelled (no approval).")
                    self.phase = AgentPhase.cancelled
                    return

            # Approved -> execute (race-safe vs. late STOP)
            await self.send_status(
                AgentPhase.executing,
                "Executing final action (simulated send)...",
            )
            await asyncio.sleep(0.5)

            async with self._lock:
                if self._cancelled:
                    # STOP arrived while we were 'executing'. Honor it.
                    await self._emit_final("cancelled", "Task cancelled by user.")
                    self.phase = AgentPhase.cancelled
                    return

                self.task.status = TaskStatus.success
                await self._persist_task()
                await self._add_event("completed", {})
                self.phase = AgentPhase.completed

            await self._safe_send_json(
                AgentFinalMessage(
                    task_id=self.task.id,
                    status="success",
                    message="Task executed successfully.",
                    ts=datetime.utcnow(),
                ).model_dump(mode="json")
            )

        except Exception as exc:  # noqa: BLE001 - top-level safety net
            logger.exception("Agent run failed for task %s", self.task.id)
            try:
                self.task.status = TaskStatus.error
                self.task.last_error = str(exc)
                await self._persist_task()
                await self._add_event("error", {"error": str(exc)})
            except Exception:  # noqa: BLE001
                logger.exception("Failed to persist error state for task %s", self.task.id)

            await self._safe_send_json(
                AgentFinalMessage(
                    task_id=self.task.id,
                    status="error",
                    message="Agent encountered an error.",
                    ts=datetime.utcnow(),
                ).model_dump(mode="json")
            )
            self.phase = AgentPhase.error

    async def _handle_cancelled(self) -> None:
        """Emit a final 'cancelled' message after STOP was received pre-approval."""

        async with self._lock:
            if self.task.status not in (TaskStatus.cancelled, TaskStatus.success, TaskStatus.error):
                self.task.status = TaskStatus.cancelled
                await self._persist_task()
                await self._add_event("user_stopped", {})

        await self._emit_final("cancelled", "Task cancelled by user.")
        self.phase = AgentPhase.cancelled

    async def _emit_final(
        self,
        status: str,
        message: str,
    ) -> None:
        await self._safe_send_json(
            AgentFinalMessage(
                task_id=self.task.id,
                status=status,  # type: ignore[arg-type]
                message=message,
                ts=datetime.utcnow(),
            ).model_dump(mode="json")
        )
