"""Logging setup: console + rotating file in ``<data_dir>/logs``.

Rule (ADR-13, ARCHITECTURE §6.2): log IDs, route templates, status codes, counts and
technical error classes only. Never log file names, paths of source documents, query
strings, request bodies, extracted text or patient identifiers.

Two safety nets enforce this for text the code does not control:

* ``RedactingFormatter`` formats tracebacks without exception messages. OS errors carry
  paths and file names, DuckDB constraint errors carry key values (hashes, relative
  paths). Only the exception classes and code locations are written, except for DPRS's
  own exceptions whose messages are fixed templates (``SAFE_MESSAGE_TYPES``). For loggers
  of modules that handle source files (``CLASS_ONLY_PREFIXES``) the traceback is cut to
  the exception class names.
* ``AccessLogMiddleware`` (app/api/access_log.py) writes the route template instead of
  the requested URL, without query string or body.
"""

from __future__ import annotations

import logging
import logging.config
import traceback
from pathlib import Path
from types import TracebackType

LOG_FORMAT = "%(asctime)s %(levelname)-7s %(name)s: %(message)s"

# Loggers of modules that open, hash, inspect or register source files (M3.4+).
CLASS_ONLY_PREFIXES: tuple[str, ...] = (
    "app.services.scan",
    "app.services.documents",
    "app.scan",
    "app.documents",
    "app.processors",
    "app.repositories.locations",
)

ExcInfo = tuple[type[BaseException], BaseException, TracebackType | None]


def _safe_message_types() -> tuple[type[BaseException], ...]:
    from app.core.errors import DPRSError  # noqa: PLC0415 - avoid an import cycle
    from app.db.connection import DatabaseError  # noqa: PLC0415

    return (DPRSError, DatabaseError)


def _chain(exc: BaseException) -> list[BaseException]:
    seen: list[BaseException] = []
    current: BaseException | None = exc
    while current is not None and current not in seen:
        seen.append(current)
        current = current.__cause__ or current.__context__
    return list(reversed(seen))


def redact_exception(ei: ExcInfo, *, class_only: bool) -> str:
    """Traceback text without exception messages (see module docstring)."""
    safe = _safe_message_types()
    parts: list[str] = []
    for exc in _chain(ei[1]):
        name = f"{type(exc).__module__}.{type(exc).__qualname__}"
        if not class_only:
            frames = traceback.extract_tb(exc.__traceback__)
            parts.append("Traceback (most recent call last):")
            parts.extend(
                f'  File "{Path(f.filename).name}", line {f.lineno}, in {f.name}' for f in frames
            )
        message = str(exc) if isinstance(exc, safe) else "<message redacted>"
        parts.append(f"{name}: {message}")
    return "\n".join(parts)


class RedactingFormatter(logging.Formatter):
    def format(self, record: logging.LogRecord) -> str:
        if record.exc_info:
            record.exc_text = None  # never reuse text cached by another (unredacted) formatter
        return super().format(record)

    def formatException(self, ei):  # type: ignore[no-untyped-def]  # noqa: N802 - stdlib API
        if ei[1] is None:
            return ""
        return redact_exception(ei, class_only=False)


class _ClassOnly(logging.Filter):
    """Marks records from file-handling modules so their tracebacks keep classes only."""

    def filter(self, record: logging.LogRecord) -> bool:
        if record.exc_info and record.name.startswith(CLASS_ONLY_PREFIXES):
            exc = record.exc_info[1]
            if exc is not None:
                record.exc_text = redact_exception(
                    (type(exc), exc, exc.__traceback__), class_only=True
                )
                record.exc_info = None
        return True


def setup_logging(level: str, logs_dir: Path) -> None:
    logs_dir.mkdir(parents=True, exist_ok=True)
    logging.config.dictConfig(
        {
            "version": 1,
            "disable_existing_loggers": False,
            "formatters": {"default": {"()": RedactingFormatter, "format": LOG_FORMAT}},
            "filters": {"class_only": {"()": _ClassOnly}},
            "handlers": {
                "console": {
                    "class": "logging.StreamHandler",
                    "formatter": "default",
                    "filters": ["class_only"],
                },
                "file": {
                    "class": "logging.handlers.RotatingFileHandler",
                    "formatter": "default",
                    "filters": ["class_only"],
                    "filename": str(logs_dir / "dprs.log"),
                    "maxBytes": 5 * 1024 * 1024,
                    "backupCount": 5,
                    "encoding": "utf-8",
                },
            },
            "root": {"level": level, "handlers": ["console", "file"]},
            "loggers": {
                # uvicorn's own access log contains the raw URL (query string included).
                "uvicorn.access": {"level": "WARNING"},
                "app.access": {"level": "INFO"},
                # HTTP client libraries log full URLs (query strings included) at INFO.
                "httpx": {"level": "WARNING"},
                "httpx2": {"level": "WARNING"},
                "httpcore": {"level": "WARNING"},
            },
        }
    )
