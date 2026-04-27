"""Database models for tasks and event log."""

from __future__ import annotations

from datetime import datetime
from enum import Enum
from typing import Any
from uuid import UUID, uuid4

from sqlalchemy import Index
from sqlmodel import JSON, Column, Field, SQLModel


class TaskStatus(str, Enum):
    """Lifecycle states surfaced to the client."""

    scheduled = "scheduled"
    running = "running"
    waiting_approval = "waiting_approval"
    success = "success"
    cancelled = "cancelled"
    error = "error"


class Task(SQLModel, table=True):
    """A user-initiated outreach task tracked end-to-end by the agent."""

    __tablename__ = "tasks"

    id: UUID = Field(default_factory=uuid4, primary_key=True, index=True)
    created_at: datetime = Field(default_factory=datetime.utcnow, nullable=False)
    updated_at: datetime = Field(default_factory=datetime.utcnow, nullable=False)
    description: str = Field(nullable=False)
    status: TaskStatus = Field(default=TaskStatus.scheduled, nullable=False)
    idempotency_key: str | None = Field(default=None, index=True)
    last_error: str | None = Field(default=None, nullable=True)


class TaskEvent(SQLModel, table=True):
    """Immutable audit log of agent state changes for a task."""

    __tablename__ = "task_events"

    id: int | None = Field(default=None, primary_key=True)
    task_id: UUID = Field(index=True, nullable=False)
    created_at: datetime = Field(default_factory=datetime.utcnow, nullable=False)
    event_type: str = Field(nullable=False)
    payload: dict[str, Any] | None = Field(sa_column=Column(JSON), default=None)


# Composite / unique indexes declared after model definitions.
Index("ix_task_idempotency_key_unique", Task.idempotency_key, unique=True)
Index(
    "ix_task_events_task_id_created_at",
    TaskEvent.task_id,
    TaskEvent.created_at,
)
