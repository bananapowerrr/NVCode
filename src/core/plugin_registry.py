# -*- coding: utf-8 -*
"""Soft plugin registry: feature flag → optional module import.

Core (bus, runtime, router, executor) is never registered here — only
optional intelligence/skills/safety layers that may be disabled.

Usage::

    from core.plugin_registry import load, status, soft_call

    conv = load("conversation")  # None if off or ImportError
    soft_call("codebase_rag", "get_rag", project_root)
"""
from __future__ import annotations

import importlib
import logging
from dataclasses import dataclass
from typing import Any, Callable

from core.feature_flags import is_enabled
from core.plugin_cache import _CACHE, _ERRORS, clear_cache

logger = logging.getLogger("agentbus.plugins")

# feature name → dotted module path (under src/)
PLUGIN_MODULES: dict[str, str] = {
    "conversation": "intelligence.conversation",
    "session_memory": "intelligence.session_memory",
    "codebase_rag": "intelligence.codebase_rag",
    "semantic_memory": "intelligence.semantic_memory",
    "sub_agents": "intelligence.sub_agent",
    "autopilot": "skills.autopilot",
    "night_scheduler": "intelligence.night_scheduler",
    "skill_learner": "skills.skill_learner",
    "diff_preview": "safety.diff_engine",
    "solution_cache": "intelligence.solution_cache",
    "skills": "skills.skills",
    "meta_classifier": "skills.meta_classifier",
    "explainability": "utils.explainability",
    "hooks": "utils.hooks",
    "file_watcher": "utils.file_watcher",
    "cost_tracker": "utils.cost_tracker",
    "task_decomposer": "skills.task_decomposer",
    "project_index": "intelligence.project_index",
    "lesson_learner": "intelligence.lesson_learner",
    "attachments": "intelligence.attachments",
    "verify_policy": "core.verify_policy",
}


@dataclass
class PluginInfo:
    name: str
    module: str
    enabled: bool
    loaded: bool
    error: str = ""


def load(name: str, *, force: bool = False) -> Any | None:
    """Import plugin module if feature enabled. Never raises."""
    key = (name or "").strip().lower().replace("-", "_")
    if not key:
        return None
    if not force and key in _CACHE:
        return _CACHE[key]
    mod_path = PLUGIN_MODULES.get(key)
    if not mod_path:
        _CACHE[key] = None
        _ERRORS[key] = "unknown plugin"
        return None
    if not is_enabled(key, default=True):
        _CACHE[key] = None
        _ERRORS[key] = "disabled"
        logger.debug("plugin %s disabled", key)
        return None
    try:
        mod = importlib.import_module(mod_path)
        _CACHE[key] = mod
        _ERRORS.pop(key, None)
        return mod
    except Exception as exc:
        _CACHE[key] = None
        _ERRORS[key] = f"{type(exc).__name__}: {exc}"
        logger.warning("plugin %s import failed: %s", key, exp)
        return None
