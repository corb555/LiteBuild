"""Shared line-oriented severity formatting for CLI tools and LiteBuild.

The first line carries a full prefix; continuation lines carry the severity
symbol so line-oriented log consumers can still classify each line.
"""
from __future__ import annotations

import logging
import sys
from typing import TextIO


PREFIXES = {
    logging.DEBUG: ("DEBUG", "DEBUG"),
    logging.INFO: ("", ""),
    logging.WARNING: ("⚠️ WARNING", "⚠️"),
    logging.ERROR: ("❌ ERROR", "❌"),
    logging.CRITICAL: ("❌ CRITICAL", "❌"),
}


def format_severity_lines(message: str, level: int) -> str:
    """Prefix nonempty lines while preserving whitespace and blank lines.

    Only the first nonempty line gets the full severity label. Continuation
    lines receive the symbol, making each line independently classifiable.
    """
    first, continuation = PREFIXES.get(int(level), (logging.getLevelName(level), logging.getLevelName(level)))
    if not first:
        return message
    seen_first = False
    result = []
    for line in message.split("\n"):
        if not line.strip():
            result.append(line)
            continue
        prefix = first if not seen_first else continuation
        result.append(f"{prefix} {line}")
        seen_first = True
    return "\n".join(result)


class SeverityFormatter(logging.Formatter):
    """Apply shared severity conventions to Python logging records."""

    def format(self, record: logging.LogRecord) -> str:
        return format_severity_lines(super().format(record), record.levelno)


def configure_logging(*, verbose: bool = False, stream: TextIO | None = None) -> None:
    """Configure CLI root logging. Call at entry point, not in libraries."""
    handler = logging.StreamHandler(stream if stream is not None else sys.stderr)
    handler.setFormatter(SeverityFormatter("%(message)s"))
    logging.basicConfig(
        level=logging.DEBUG if verbose else logging.INFO,
        handlers=[handler],
        force=True,
    )
