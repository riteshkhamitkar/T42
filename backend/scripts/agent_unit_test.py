"""Offline unit tests for the agent state machine, race-safe interrupts,
and the Pydantic discriminated unions for client/server WebSocket messages.

Run with:
    python scripts/agent_unit_test.py
"""

from __future__ import annotations

import asyncio
import sys
from datetime import datetime
from typing import Any
from uuid import uuid4

from pydantic import TypeAdapter

# Ensure we can import the app package when run from /backend.
sys.path.insert(0, ".")

from app.agent import AgentPhase, AgentSession  # noqa: E402
from app.models import Task, TaskStatus  # noqa: E402
from app.schemas import (  # noqa: E402
    AgentApproveMessage,
    AgentClientMessage,
    AgentInitMessage,
    AgentServerMessage,
    AgentStopMessage,
)


class FakeWebSocket:
    def __init__(self) -> None:
        self.sent: list[dict[str, Any]] = []

    async def send_json(self, data: dict[str, Any]) -> None:
        self.sent.append(data)


class FakeSession:
    """Fake AsyncSession for unit tests; just collects writes."""

    def __init__(self) -> None:
        self.adds: list[Any] = []
        self.commits = 0
        self.refreshes = 0

    def add(self, obj: Any) -> None:
        self.adds.append(obj)

    async def commit(self) -> None:
        self.commits += 1

    async def refresh(self, obj: Any) -> None:
        self.refreshes += 1


class FakeLLM:
    def __init__(self, delay: float = 0.05) -> None:
        self.delay = delay

    async def generate_draft(self, description: str) -> str:
        await asyncio.sleep(self.delay)
        return f"DRAFT for: {description}"

    async def self_review(self, initial_draft: str, description: str) -> str:
        await asyncio.sleep(self.delay)
        return initial_draft + " (reviewed)"


def make_session(llm_delay: float = 0.05) -> tuple[AgentSession, FakeWebSocket, Task]:
    task = Task(id=uuid4(), description="unit test", status=TaskStatus.scheduled)
    ws = FakeWebSocket()
    db = FakeSession()
    llm = FakeLLM(delay=llm_delay)
    session = AgentSession(task=task, websocket=ws, llm=llm, db=db)  # type: ignore[arg-type]
    return session, ws, task


async def test_approve_flow() -> None:
    print("[test] approve flow ...", end=" ")
    session, ws, task = make_session()

    run = asyncio.create_task(session.start("hello"))
    # Wait until the agent is at waiting_approval
    while session.phase != AgentPhase.waiting_approval:
        if run.done():
            break
        await asyncio.sleep(0.01)

    await session.approve()
    await run

    final = ws.sent[-1]
    assert final["type"] == "final" and final["status"] == "success", final
    assert task.status == TaskStatus.success, task.status
    print("OK")


async def test_stop_before_draft() -> None:
    print("[test] stop before draft ...", end=" ")
    session, ws, task = make_session(llm_delay=0.5)

    run = asyncio.create_task(session.start("hello"))
    await asyncio.sleep(0.01)
    await session.cancel()
    await run

    final = ws.sent[-1]
    assert final["type"] == "final" and final["status"] == "cancelled", final
    assert task.status == TaskStatus.cancelled, task.status
    print("OK")


async def test_stop_during_waiting_approval() -> None:
    print("[test] stop during waiting_approval ...", end=" ")
    session, ws, task = make_session()

    run = asyncio.create_task(session.start("hello"))
    while session.phase != AgentPhase.waiting_approval:
        if run.done():
            break
        await asyncio.sleep(0.01)

    await session.cancel()
    await run

    final = ws.sent[-1]
    assert final["type"] == "final" and final["status"] == "cancelled", final
    assert task.status == TaskStatus.cancelled, task.status
    print("OK")


async def test_stop_after_success_does_not_overwrite() -> None:
    print("[test] stop after success ...", end=" ")
    session, ws, task = make_session()

    run = asyncio.create_task(session.start("hello"))
    while session.phase != AgentPhase.waiting_approval:
        if run.done():
            break
        await asyncio.sleep(0.01)
    await session.approve()
    await run
    assert task.status == TaskStatus.success

    # Late stop — must NOT overwrite SUCCESS.
    await session.cancel()
    assert task.status == TaskStatus.success, task.status
    print("OK")


async def test_race_approve_and_stop() -> None:
    """Approve and stop arrive 'simultaneously'. Final outcome must be deterministic
    and the DB row must agree with the wire 'final' message."""
    print("[test] race approve+stop ...", end=" ")

    success = 0
    cancelled = 0
    for _ in range(8):
        session, ws, task = make_session()
        run = asyncio.create_task(session.start("hello"))
        while session.phase != AgentPhase.waiting_approval:
            if run.done():
                break
            await asyncio.sleep(0.005)
        # Fire approve and stop "at the same time".
        await asyncio.gather(session.approve(), session.cancel())
        await run

        final_msg = ws.sent[-1]
        assert final_msg["type"] == "final"
        assert final_msg["status"] == task.status.value, (
            f"Wire/DB disagreement: wire={final_msg['status']} db={task.status}"
        )
        if final_msg["status"] == "success":
            success += 1
        elif final_msg["status"] == "cancelled":
            cancelled += 1
        else:
            raise AssertionError(f"Unexpected final {final_msg}")

    print(f"OK (success={success}, cancelled={cancelled})")


def test_message_unions() -> None:
    print("[test] discriminated unions ...", end=" ")
    tid = uuid4()

    client_adapter: TypeAdapter[AgentClientMessage] = TypeAdapter(AgentClientMessage)
    init = client_adapter.validate_python({"type": "init", "task_id": str(tid), "description": "x"})
    assert isinstance(init, AgentInitMessage)
    appr = client_adapter.validate_python({"type": "approve", "task_id": str(tid)})
    assert isinstance(appr, AgentApproveMessage)
    stop = client_adapter.validate_python({"type": "stop", "task_id": str(tid)})
    assert isinstance(stop, AgentStopMessage)

    server_adapter: TypeAdapter[AgentServerMessage] = TypeAdapter(AgentServerMessage)
    s = server_adapter.validate_python(
        {
            "type": "status",
            "task_id": str(tid),
            "phase": "drafting",
            "message": "hi",
            "ts": datetime.utcnow().isoformat(),
        }
    )
    assert s.type == "status"

    print("OK")


async def main() -> int:
    test_message_unions()
    await test_approve_flow()
    await test_stop_before_draft()
    await test_stop_during_waiting_approval()
    await test_stop_after_success_does_not_overwrite()
    await test_race_approve_and_stop()
    print("\nALL UNIT TESTS PASSED")
    return 0


if __name__ == "__main__":
    raise SystemExit(asyncio.run(main()))
