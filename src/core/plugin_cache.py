# -*- coding: utf-8 -*-
"""Plugin import cache — shared by plugin_registry and feature_flags.

Separated so feature_flags.apply_preset can clear the cache without a
module cycle: feature_flags ↔ plugin_registry.
"""
from __future__ import annotations

from typing import Any

_CACHE: dict[str, Any | None] = {}
_ERRORS: dict[str, str] = {}


def clear_cache() -> None:
    """Drop import cache (after flag change / hot-reload)."""
    _CACHE.clear()
    _ERRORS.clear()


def get_cache() -> dict[str, Any | None]:
    return _CACHE


def get_errors() -> dict[str, str]:
    return _ERRORS
