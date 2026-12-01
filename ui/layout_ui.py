# -*- coding: utf-8 -*
"""Layout / footer helpers extracted from main_window."""
from __future__ import annotations


def update_footer(host, *, busy: bool = False) -> None:
    """Refresh bottom status bar (dispatcher + queue + cost)."""
    try:
        from ui.dispatcher_ctl import is_running as disp_is_running
        running = disp_is_running()
    except Exception:
        running = False
    try:
        from ui.metrics_panel import _queue_counts
        q = _queue_counts()
        queue = q.get("incoming", 0) + q.get("processing", 0)
    except Exception:
        queue = "—"
    try:
        status = "on" if running else "off"
        host.footer_status.configure(
            text=f"dispatcher: {status}  ·  queue: {queue}"
        )
    except Exception:
        pass
    if busy:
        try:
            host.footer_hint.configure(text="…")
        except Exception:
            pass


def apply_layout_preset(host, name: str) -> None:
    """Apply a named layout preset if host supports it."""
    try:
        from app.layout_prefs import apply_preset
        apply_preset(host, name)
    except Exception:
        pass


def apply_workspace_mode(host, mode_id: str) -> None:
    """Switch workspace mode (agent/code/project/full)."""
    try:
        from app.workspace_mode import apply_mode
        apply_mode(host, mode_id)
    except Exception:
        pass
