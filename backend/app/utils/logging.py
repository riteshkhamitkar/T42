"""Centralized logging setup."""

from __future__ import annotations

import logging
import os
import sys
from logging import Logger

_INITIALIZED = False


def _configure_root() -> None:
    global _INITIALIZED
    if _INITIALIZED:
        return

    level_name = os.getenv("LOG_LEVEL", "INFO").upper()
    level = getattr(logging, level_name, logging.INFO)

    handler = logging.StreamHandler(sys.stdout)
    handler.setFormatter(
        logging.Formatter(
            fmt="%(asctime)s | %(levelname)-7s | %(name)s | %(message)s",
            datefmt="%Y-%m-%dT%H:%M:%S",
        )
    )

    root = logging.getLogger()
    # Avoid duplicate handlers when uvicorn reloads.
    root.handlers = [handler]
    root.setLevel(level)

    _INITIALIZED = True


def get_logger(name: str) -> Logger:
    """Return a configured logger for the given module name."""

    _configure_root()
    return logging.getLogger(name)
