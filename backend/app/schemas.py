"""Pydantic DTOs for REST and WebSocket payloads."""

from __future__ import annotations

from datetime import datetime
from typing import Annotated, Literal, Union
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field

from .models import TaskStatus

# ---------------------------------------------------------------------------
# REST DTOs
# ---------------------------------------------------------------------------


class TaskCreateRequest(BaseModel):
    """Body for ``POST /v1/tasks``."""

    description: str = Field(min_length=1, max_length=2000)


class TaskResponse(BaseModel):
    """Serialized representation of a task."""

    id: UUID
    description: str
    status: TaskStatus
    created_at: datetime
    updated_at: datetime
    last_error: str | None = None

    model_config = ConfigDict(from_attributes=True)


# ---------------------------------------------------------------------------
# WebSocket: server -> client
# ---------------------------------------------------------------------------


AgentPhaseLiteral = Literal[
    "searching_vendors",
    "analyzing_pricing",
    "drafting",
    "self_review",
    "waiting_approval",
    "executing",
    "success",
    "cancelled",
    "error",
]


class AgentStatusMessage(BaseModel):
    type: Literal["status"] = "status"
    task_id: UUID
    phase: AgentPhaseLiteral
    message: str
    ts: datetime


class AgentDraftMessage(BaseModel):
    type: Literal["draft"] = "draft"
    task_id: UUID
    draft_text: str
    ts: datetime


class AgentFinalMessage(BaseModel):
    type: Literal["final"] = "final"
    task_id: UUID
    status: Literal["success", "cancelled", "error"]
    message: str
    ts: datetime


AgentServerMessage = Annotated[
    Union[AgentStatusMessage, AgentDraftMessage, AgentFinalMessage],
    Field(discriminator="type"),
]


# ---------------------------------------------------------------------------
# WebSocket: client -> server
# ---------------------------------------------------------------------------


class AgentInitMessage(BaseModel):
    type: Literal["init"] = "init"
    task_id: UUID
    description: str


class AgentApproveMessage(BaseModel):
    type: Literal["approve"] = "approve"
    task_id: UUID


class AgentStopMessage(BaseModel):
    type: Literal["stop"] = "stop"
    task_id: UUID


AgentClientMessage = Annotated[
    Union[AgentInitMessage, AgentApproveMessage, AgentStopMessage],
    Field(discriminator="type"),
]
