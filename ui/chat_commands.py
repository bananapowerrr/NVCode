# -*- coding: utf-8 -*
"""Chat slash-commands for MainWindow (extracted to keep main_window smaller)."""
from __future__ import annotations

from typing import Any

from ui.dispatcher_ctl import is_running as disp_is_running
from ui.paths import agentbus_root


def handle_chat_command(host, cmd: str) -> bool:
    c = (cmd or "").strip().lower()
    if c in ("/help", "/?"):
        host.chat.append(
            "System",
            "Язык UI: ? почему · ⚠ проблема · → действие · ↶ Undo\n"
            "Agent · … — профиль · Ctrl+K — палитра\n"
            "После DONE: Review / Continue / Undo\n"
            "\n"
            "Команды:\n"
            "/help — справка\n"
            "/status — dispatcher + очередь\n"
            "/compose — форма новой задачи\n"
            "/audit — аудит проекта\n"
            "/health — project health\n"
            "/plan — текущий LivingPlan\n"
            "/workflow — Audit→Advisor→Plan\n"
            "/workers — workers.yaml\n"
            "/metrics — обновить метрики\n"
            "/history — обновить историю\n"
            "/clear — очистить чат",
        )
        return True
    if c == "/clear":
        host.chat.clear_history() if hasattr(host.chat, "clear_history") else host.chat._clear_history()
        return True

    if c in ("/compose", "/composer"):
        try:
            host._open_composer()
        except Exception as exp:
            host.chat.append("System", f"compose: {exp}")
        return True
    if c == "/audit":
        try:
            root = host._current_project_root()
            from app.project_service import ProjectService
            text = ProjectService(root).run_audit_text()
            host.chat.append("System", (text or "empty audit")[:4000], kind="system")
        except Exception as exp:
            host.chat.append("System", f"audit: {exp}")
        return True
    if c == "/health":
        try:
            root = host._current_project_root()
            from app.project_service import ProjectService
            text = ProjectService(root).get_health_text()
            host.chat.append("System", (text or "no health")[:4000], kind="system")
        except Exception as exp:
            host.chat.append("System", f"health: {exp}")
        return True
    if c == "/plan":
        try:
            root = host._current_project_root()
            from app.plan_service import PlanService
            data = PlanService(root).list_plan()
            steps = data.get("steps") if isinstance(data, dict) else data
            if not isinstance(steps, list):
                steps = []
            lines_out = ["LivingPlan:"]
            for s in steps[:20]:
                if isinstance(s, dict):
                    lines_out.append(f"  · {s.get('id') or s.get('title') or s}")
                else:
                    lines_out.append(f"  · {s}")
            host.chat.append("System", "\n".join(lines_out)[:4000], kind="system")
        except Exception as exp:
            host.chat.append("System", f"plan: {exp}")
        return True
    if c.startswith("/accept"):
        try:
            parts = c.split()
            idx = int(parts[1]) - 1 if len(parts) > 1 else 0
            root = host._current_project_root()
            from app.project_workflow import ProjectWorkflow
            r = ProjectWorkflow(root).accept_finding(max(0, idx))
            host.chat.append("System", str(r)[:2000], kind="system")
        except Exception as exp:
            host.chat.append("System", f"accept: {exp}")
        return True
    if c == "/workflow":
        try:
            root = host._current_project_root()
            from app.project_workflow import ProjectWorkflow
            text = ProjectWorkflow(root).format_preview()
            host.chat.append("System", (text or "empty")[:4000], kind="system")
        except Exception as exp:
            host.chat.append("System", f"workflow: {exp}")
        return True
    if c == "/metrics":
        try:
            host.metrics.refresh()
            host.chat.append("System", "Метрики обновлены.")
        except Exception as exp:
            host.chat.append("System", f"metrics: {exp}")
        return True
    if c == "/history":
        try:
            host.history.refresh()
            host.chat.append("System", "История обновлена.")
        except Exception as exp:
            host.chat.append("System", f"history: {exp}")
        return True
    if c == "/status":
        from ui.metrics_panel import _queue_counts
        q = _queue_counts()
        running = disp_is_running()
        pol = ""
        try:
            from ui.paths import ensure_sys_path
            ensure_sys_path()
            from core.policy import load_policy
            p = load_policy()
            pol = f"policy={p.name} cloud={p.allow_cloud}"
        except Exception:
            pol = "policy=?"
        host.chat.append(
            "System",
            f"dispatcher={'active' if running else 'idle'}\n"
            f"desktop_queue={q.get('desktop', 0)}\n"
            f"filebus in={q['incoming']} run={q['processing']} done={q['done']} "
            f"err={q['errors']} def={q['deferred']}\n"
            f"{pol}\n"
            f"primary=desktop chat",
        )
        return True
    if c == "/workers":
        import yaml
        path = agentbus_root() / "config" / "workers.yaml"
        try:
            workers = yaml.safe_load(path.read_text(encoding="utf-8")) or []
            lines = []
            for w in workers:
                if not isinstance(w, dict):
                    continue
                lines.append(
                    f"{w.get('name')}: en={w.get('enabled', True)} "
                    f"prio={w.get('priority')} {w.get('provider')}/{w.get('model')}"
                )
            host.chat.append("System", "\n".join(lines) or "workers.yaml пуст")
        except Exception as exp:
            host.chat.append("System", str(exp))
        return True
    return False
