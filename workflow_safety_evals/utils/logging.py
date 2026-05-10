"""Tiny logging helper. Uses Rich when available; otherwise falls back to stdlib."""

from __future__ import annotations

import logging
from typing import Any

_HANDLERS_CONFIGURED = False


def get_logger(name: str = "workflow_safety_evals", level: int = logging.INFO) -> logging.Logger:
    """Return a configured logger.

    Configures a single root handler the first time it's called.
    Uses ``rich.logging.RichHandler`` if Rich is importable.
    """
    global _HANDLERS_CONFIGURED
    logger = logging.getLogger(name)
    if not _HANDLERS_CONFIGURED:
        handler: logging.Handler
        try:
            from rich.logging import RichHandler

            handler = RichHandler(rich_tracebacks=True, show_path=False, markup=False)
            fmt = "%(message)s"
        except Exception:  # pragma: no cover - rich is a hard dep but handle gracefully
            handler = logging.StreamHandler()
            fmt = "%(asctime)s %(levelname)s %(name)s: %(message)s"
        handler.setFormatter(logging.Formatter(fmt))
        root = logging.getLogger("workflow_safety_evals")
        root.addHandler(handler)
        root.setLevel(level)
        root.propagate = False
        _HANDLERS_CONFIGURED = True
    logger.setLevel(level)
    return logger


def emit(_logger: logging.Logger, msg: str, **fields: Any) -> None:
    """Helper for structured-ish log lines without a heavy dep."""
    if fields:
        suffix = " ".join(f"{k}={v!r}" for k, v in fields.items())
        _logger.info("%s %s", msg, suffix)
    else:
        _logger.info(msg)
