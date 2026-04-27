"""LLM abstraction supporting OpenAI and Gemini through the OpenAI SDK."""

from __future__ import annotations

from typing import Any, cast

from openai import AsyncOpenAI

from .config import LLMProvider, get_settings
from .utils.logging import get_logger
from .utils.retry import with_retries

logger = get_logger(__name__)


class LLMClient:
    """Thin wrapper around the async OpenAI SDK that supports a Gemini base URL."""

    def __init__(self) -> None:
        settings = get_settings()
        if settings.LLM_PROVIDER == LLMProvider.openai:
            if not settings.OPENAI_API_KEY:
                logger.warning(
                    "LLM_PROVIDER=openai but OPENAI_API_KEY is not set; calls will fail."
                )
            self.client = AsyncOpenAI(
                api_key=settings.OPENAI_API_KEY or "missing",
                base_url=settings.OPENAI_BASE_URL or None,
            )
            self.model = settings.DEFAULT_MODEL
        else:
            if not settings.GEMINI_API_KEY:
                logger.warning(
                    "LLM_PROVIDER=gemini but GEMINI_API_KEY is not set; calls will fail."
                )
            self.client = AsyncOpenAI(
                api_key=settings.GEMINI_API_KEY or "missing",
                base_url=settings.GEMINI_BASE_URL,
            )
            self.model = settings.GEMINI_MODEL

        self.provider: LLMProvider = settings.LLM_PROVIDER
        logger.info("LLMClient initialized: provider=%s model=%s", self.provider, self.model)

    async def _chat(self, messages: list[dict[str, Any]]) -> str:
        async def _call() -> str:
            resp = await self.client.chat.completions.create(
                model=self.model,
                messages=cast(Any, messages),
            )
            choices = resp.choices
            if not choices:
                raise RuntimeError("LLM returned no choices")
            return choices[0].message.content or ""

        return await with_retries(_call)

    async def generate_draft(self, description: str) -> str:
        """Produce an initial outreach draft for the user's task description."""

        messages: list[dict[str, Any]] = [
            {
                "role": "system",
                "content": (
                    "You are a senior outreach agent. "
                    "You research vendors, analyze pricing, and draft concise, "
                    "clear outreach messages."
                ),
            },
            {
                "role": "user",
                "content": (
                    "Research relevant vendors, analyze pricing qualitatively, "
                    "and draft an outreach email based on this task: "
                    f"{description}"
                ),
            },
        ]
        return await self._chat(messages)

    async def self_review(self, initial_draft: str, description: str) -> str:
        """Refine the draft for tone and clarity without changing facts."""

        messages: list[dict[str, Any]] = [
            {
                "role": "system",
                "content": (
                    "You are reviewing your own draft. "
                    "Improve tone for clarity, friendliness, and concision, "
                    "without changing factual content. "
                    "Reply with the improved draft only."
                ),
            },
            {
                "role": "user",
                "content": (
                    "Original task description:\n"
                    f"{description}\n\n"
                    "Your initial draft:\n"
                    f"{initial_draft}"
                ),
            },
        ]
        return await self._chat(messages)
