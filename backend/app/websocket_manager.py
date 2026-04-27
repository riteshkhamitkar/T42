"""In-memory registry of active agent sessions, keyed by task id."""

from __future__ import annotations

from uuid import UUID

from .agent import AgentSession

_sessions: dict[UUID, AgentSession] = {}


def register_session(task_id: UUID, session: AgentSession) -> None:
    """Register a session for a task. Overwrites any prior session."""

    _sessions[task_id] = session


def get_session(task_id: UUID) -> AgentSession | None:
    """Return the active session for ``task_id`` if one exists."""

    return _sessions.get(task_id)


def remove_session(task_id: UUID) -> None:
    """Remove a session if present. Idempotent."""

    _sessions.pop(task_id, None)
