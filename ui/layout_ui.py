# -*- coding: utf-8 -*-
"""Layout / footer helpers extracted from main_window."""
from __future__ import annotations


def update_footer(host, *, busy: bool = False) -> None:
    """FC-21: unified footer — dispatcher · queue · plan."""
    try:
        from ui.status_labels import format_footer
        from ui.dispatcher_ctl import is_running
        on = bool(is_running())
        n = 0
        try:
            from ui.metrics_panel import _queue_counts
            q = _queue_counts() or {}
            n = int(q.get("desktop") or q.get("queued") or q.get("pending") or 0)
        except Exception:
            n = 0
        plan_active = None
        plan_pending = None
        try:
            root = host._current_project_root()
            from app.plan_service import PlanService
            data = PlanService(root).list_plan()
            steps = data.get("steps") or []
            plan_active = int(data.get("active") or 0)
            plan_pending = sum(
                1
                for s in steps
                if isinstance(s, dict)
                and str(s.get("status") or "").upper() in ("PENDING", "READY", "TODO", "")
            )
        except Exception:
            pass
        problems_n = 0
        try:
            if getattr(host, "problems_panel", None) and getattr(host.problems_panel, "_rows", None):
                problems_n = len(host.problems_panel._rows)
        except Exception:
            problems_n = 0
        dirty_n = 0
        try:
            ed = getattr(host, "editor", None)
            if ed is not None and hasattr(ed, "dirty_count"):
                dirty_n = int(ed.dirty_count())
        except Exception:
            dirty_n = 0
        text = format_footer(
            dispatcher_on=on,
            queue_n=n,
            busy=busy,
            plan_active=plan_active,
            plan_pending=plan_pending,
            problems_n=problems_n,
            dirty_n=dirty_n,
        )
        if hasattr(host, "footer_status"):
            host.footer_status.configure(text=text)
        if hasattr(host, "disp_badge"):
            from ui.i18n_ui import t as _t
            host.disp_badge.configure(
                text=_t("disp_on", default="диспетчер активен") if on else _t("disp_off", default="диспетчер выключен")
            )
    except Exception:
        pass
