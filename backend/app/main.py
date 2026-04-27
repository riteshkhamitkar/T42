"""FastAPI application: REST endpoints + agent WebSocket."""

from __future__ import annotations

import asyncio
from contextlib import asynccontextmanager
from typing import Any
from uuid import UUID

from fastapi import (
    Depends,
    FastAPI,
    Header,
    HTTPException,
    Request,
    WebSocket,
    WebSocketDisconnect,
    status,
)
from fastapi.middleware.cors import CORSMiddleware
from pydantic import TypeAdapter, ValidationError
from sqlalchemy.ext.asyncio import AsyncSession
from sqlmodel import select

from .agent import AgentSession
from .config import get_settings
from .db import async_session_maker, get_session, init_db
from .llm import LLMClient
from .models import Task, TaskStatus
from .schemas import (
    AgentApproveMessage,
    AgentClientMessage,
    AgentInitMessage,
    AgentStopMessage,
    TaskCreateRequest,
    TaskResponse,
)
from .utils.logging import get_logger
from .websocket_manager import register_session, remove_session

logger = get_logger(__name__)
settings = get_settings()

_client_message_adapter: TypeAdapter[AgentClientMessage] = TypeAdapter(AgentClientMessage)


@asynccontextmanager
async def _lifespan(app: FastAPI):
    await init_db()
    logger.info("FastAPI lifespan: startup complete.")
    yield
    logger.info("FastAPI lifespan: shutting down.")


app = FastAPI(
    title="TryAngle42 Agentic Communication Bridge",
    version="0.1.0",
    lifespan=_lifespan,
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


# ---------------------------------------------------------------------------
# Health / root
# ---------------------------------------------------------------------------


@app.get("/")
async def root() -> dict[str, Any]:
    return {
        "service": "tryangle42-backend",
        "version": "0.1.0",
        "llm_provider": settings.LLM_PROVIDER.value,
        "model": (
            settings.DEFAULT_MODEL
            if settings.LLM_PROVIDER.value == "openai"
            else settings.GEMINI_MODEL
        ),
    }


@app.get("/health")
async def health() -> dict[str, str]:
    return {"status": "ok"}


# ---------------------------------------------------------------------------
# REST: Tasks
# ---------------------------------------------------------------------------


@app.post("/v1/tasks", response_model=TaskResponse)
async def create_task(
    payload: TaskCreateRequest,
    request: Request,
    db: AsyncSession = Depends(get_session),
    idempotency_key: str | None = Header(default=None, alias="Idempotency-Key"),
) -> TaskResponse:
    """Create a task. Honors the ``Idempotency-Key`` header."""

    _ = request  # reserved for future per-request context

    if idempotency_key:
        stmt = select(Task).where(Task.idempotency_key == idempotency_key)
        existing = (await db.scalars(stmt)).first()
        if existing is not None:
            logger.info(
                "Idempotent task hit: key=%s existing_id=%s", idempotency_key, existing.id
            )
            return TaskResponse.model_validate(existing)

    task = Task(
        description=payload.description,
        status=TaskStatus.scheduled,
        idempotency_key=idempotency_key,
    )
    db.add(task)
    await db.commit()
    await db.refresh(task)
    logger.info("Task created id=%s status=%s", task.id, task.status)
    return TaskResponse.model_validate(task)


@app.get("/v1/tasks", response_model=list[TaskResponse])
async def list_tasks(db: AsyncSession = Depends(get_session)) -> list[TaskResponse]:
    stmt = select(Task).order_by(Task.created_at.desc())
    tasks = (await db.scalars(stmt)).all()
    return [TaskResponse.model_validate(t) for t in tasks]


@app.get("/v1/tasks/{task_id}", response_model=TaskResponse)
async def get_task(
    task_id: UUID,
    db: AsyncSession = Depends(get_session),
) -> TaskResponse:
    task = await db.get(Task, task_id)
    if task is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Task not found",
        )
    return TaskResponse.model_validate(task)


# ---------------------------------------------------------------------------
# WebSocket: agent
# ---------------------------------------------------------------------------


@app.websocket("/v1/agent/connect")
async def agent_ws(websocket: WebSocket, task_id: UUID) -> None:
    """Real-time channel that drives an agent run for a single task."""

    await websocket.accept()

    # We open our own session for the lifetime of the WebSocket so that
    # AgentSession can persist updates without colliding with FastAPI's
    # request-scoped DI session lifecycle.
    async with async_session_maker() as db:
        task = await db.get(Task, task_id)
        if task is None:
            await websocket.close(code=4404)
            return

        llm = LLMClient()
        session = AgentSession(task=task, websocket=websocket, llm=llm, db=db)
        register_session(task_id, session)
        run_task: asyncio.Task[None] | None = None

        try:
            while True:
                try:
                    raw = await websocket.receive_json()
                except WebSocketDisconnect:
                    break

                try:
                    msg = _client_message_adapter.validate_python(raw)
                except ValidationError as exc:
                    logger.warning("Invalid client message on task=%s: %s", task_id, exc)
                    await websocket.send_json(
                        {"type": "error", "message": "Invalid message format."}
                    )
                    continue

                if isinstance(msg, AgentInitMessage):
                    if run_task is not None and not run_task.done():
                        logger.info("Init received but run already active for %s.", task_id)
                        continue
                    run_task = asyncio.create_task(session.start(msg.description))
                elif isinstance(msg, AgentApproveMessage):
                    await session.approve()
                elif isinstance(msg, AgentStopMessage):
                    await session.cancel()

        finally:
            # Wait briefly for the run to finalize so DB writes complete cleanly.
            if run_task is not None and not run_task.done():
                try:
                    await asyncio.wait_for(run_task, timeout=5.0)
                except (TimeoutError, asyncio.TimeoutError):
                    logger.warning("Agent run did not complete within shutdown grace period.")
                except Exception:  # noqa: BLE001
                    logger.exception("Agent run errored during shutdown.")

            remove_session(task_id)
            try:
                await websocket.close()
            except Exception:  # noqa: BLE001
                pass
