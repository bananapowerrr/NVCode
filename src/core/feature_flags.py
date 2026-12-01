# -*- coding: utf-8 -*
"""Central feature flags with YAML + env overrides and graceful import helper.

Usage::

    from core.feature_flags import is_enabled, optional_import

    if is_enabled("conversation"):
        mod = optional_import("conversation")
        if mod is not None:
            ...

Env: ``AGENTBUS_FEATURE_CONVERSATION=0`` disables ``conversation``.
Missing config file → all known features default to True (safe for upgrades).
"""
from __future__ import annotations

import importlib
import logging
import os
from pathlib import Path
from typing import Any

logger = logging.getLogger("agentbus.features")

# Canonical names (yaml keys / env suffix lower)
KNOWN_FEATURES: tuple[str, ...] = (
    "conversation",
    "session_memory",
    "codebase_rag",
    "semantic_memory",
    "sub_agents",
    "autopilot",
    "night_scheduler",
    "skill_learner",
    "diff_preview",
    "solution_cache",
    "skills",
    "meta_classifier",
    "explainability",
    "hooks",
    "file_watcher",
    "cost_tracker",
    "task_decomposer",
    "project_index",
    "lesson_learner",
    "attachments",
    "verify_policy",
    "phone_filebus",
    "remote_filebus",
)

_DEFAULTS: dict[str, bool] = {name: True for name in KNOWN_FEATURES}
# Optional remote modules off by default (desktop chat is primary)
_DEFAULTS["phone_filebus"] = False
_DEFAULTS["remote_filebus"] = False
_FLAGS: dict[str, bool] | None = None
_CONFIG_PATH: Path | None = None


def _config_candidates() -> list[Path]:
    here = Path(__file__).resolve().parent  # src/core
    root = here.parents[1]  # AgentBus root
    out: list[Path] = []
    env = os.getenv("AGENTBUS_FEATURE_FLAGS", "").strip()
    if env:
        out.append(Path(env))
    out.append(root / "config" / "feature_flags.yaml")
    out.append(root / "feature_flags.yaml")
    return out


def _coerce_bool(value: Any, default: bool = True) -> bool:
    if value is None:
        return default
    if isinstance(value, bool):
        return value
    if isinstance(value, (int, float)):
        return bool(value)
    s = str(value).strip().lower()
    if s in {"1", "true", "yes", "on", "enable", "enabled"}:
        return True
    if s in {"0", "false", "no", "off", "disable", "disabled"}:
        return False
    return default


def _load_yaml_flags() -> dict[str, bool]:
    flags = dict(_DEFAULTS)
    path: Path | None = None
    for cand in _config_candidates():
        if cand.is_file():
            path = cand
            break
    global _CONFIG_PATH
    _CONFIG_PATH = path
    if path is None:
        return flags
    try:
        import yaml  # type: ignore
        data = yaml.safe_load(path.read_text(encoding="utf-8")) or {}
    except Exception as exc:
        logger.warning("feature_flags: cannot read %s: %s", path, exp)
        return flags
    section = data.get("features") if isinstance(data, dict) else None
    if not isinstance(section, dict):
        section = data if isinstance(data, dict) else {}
    for key, val in section.items():
        name = str(key).strip().lower().replace("-", "_")
        flags[name] = _coerce_bool(val, flags.get(name, True))
    return flags
