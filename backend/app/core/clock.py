"""Deterministic clock for repeatable results."""

from __future__ import annotations

import time

from app.core.config import get_settings


def now_unix() -> int:
    """Get current unix timestamp, respecting FIXED_NOW_UNIX if set."""
    settings = get_settings()
    if settings.fixed_now_unix:
        return settings.fixed_now_unix
    return int(time.time())
