"""Exponential-backoff retry helper for async callables."""

from __future__ import annotations

import asyncio
import random
from collections.abc import Awaitable, Callable
from typing import TypeVar

from .logging import get_logger

T = TypeVar("T")

logger = get_logger(__name__)


async def with_retries(
    coro_factory: Callable[[], Awaitable[T]],
    attempts: int = 3,
    initial_delay: float = 1.0,
    backoff: float = 2.0,
    max_jitter_ratio: float = 0.3,
) -> T:
    """Invoke ``coro_factory()`` up to ``attempts`` times with exponential backoff.

    The factory is called fresh for each attempt to avoid reusing exhausted
    awaitables. Jitter is added to reduce thundering-herd effects.
    """

    delay = initial_delay
    last_exc: Exception | None = None

    for attempt in range(1, attempts + 1):
        try:
            return await coro_factory()
        except Exception as exc:  # noqa: BLE001 - rethrown after final attempt
            last_exc = exc
            if attempt == attempts:
                logger.warning(
                    "Retry exhausted after %d attempts: %s", attempts, exc
                )
                raise
            jitter = random.uniform(0, max_jitter_ratio * delay)
            sleep_for = delay + jitter
            logger.info(
                "Attempt %d/%d failed (%s). Retrying in %.2fs...",
                attempt,
                attempts,
                exc,
                sleep_for,
            )
            await asyncio.sleep(sleep_for)
            delay *= backoff

    # Defensive: should be unreachable because the loop either returns or raises.
    assert last_exc is not None
    raise last_exc
