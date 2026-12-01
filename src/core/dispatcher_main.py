# -*- coding: utf-8 -*-
"""AgentBus Dispatcher — логика запуска (лежит в src/)."""
from __future__ import annotations
import shutil
import subprocess
import sys
import traceback
from pathlib import Path

# AgentBus root = parent of src/ (this file lives in src/core/)
ROOT = Path(__file__).resolve().parents[2]
SRC = Path(__file__).resolve().parents[1]
for p in (SRC, ROOT):
    s = str(p)
    if s not in sys.path:
        sys.path.insert(0, s)



def _ver_label(name: str, path: str, args=("--version",), cwd=None, tmo=20) -> str:
    if not path:
        return f"{name} = не найден"
    line = "n/a"
    try:
        r = subprocess.run(
            [path, *args], capture_output=True, text=True, timeout=tmo,
            cwd=cwd, creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
        out = (r.stdout or r.stderr or "").strip().splitlines()
        line = out[0] if out else f"exit={r.returncode}"
    except FileNotFoundError:
        line = "не найден"
    except Exception as exp:
        line = f"ошибка: {type(exp).__name__}"
    return f"{name} = {path}\n    {line}"


# Diagnose implementation lives in core.diagnose_cli (cycle break with runtime).
from core.diagnose_cli import (  # noqa: F401
    _diag_header,
    _diag_config,
    _diag_projects,
    _diag_modules,
    _diag_providers,
    _diag_budget_metrics_env,
    _diag_task_channel,
    _diag_flags_policy,
    _diag_runtimes_backends,
    _diagnose,
    run_diagnose,
    diagnose,
)

diagnose = _diagnose


def _main_init() -> None:
    try:
        from cli.init_wizard import run_init_wizard
        raise SystemExit(run_init_wizard(verbose=True))
    except SystemExit:
        raise
    except Exception:
        traceback.print_exc()
        raise SystemExit(1)


def _main_recipe(argv: list[str]) -> None:
    try:
        from cli.recipes import emit_recipe, list_recipes
        # parse: --recipe NAME [--target PATH] [--project P] [--channel C]
        name = ""
        target = ""
        project = ""
        channel = "gpt"
        if "--recipe" in argv:
            i = argv.index("--recipe")
            if i + 1 < len(argv) and not argv[i + 1].startswith("-"):
                name = argv[i + 1]
        if name in ("list", "ls", ""):
            for r in list_recipes():
                rid = r.get("metadata", {}).get("recipe") or r.get("id") or "?"
                print(f"  {rid}: {(r.get('message') or '')[:60]}...")
            raise SystemExit(0)
        if "--target" in argv:
            j = argv.index("--target")
            if j + 1 < len(argv):
                target = argv[j + 1]
        if "--project" in argv:
            j = argv.index("--project")
            if j + 1 < len(argv):
                project = argv[j + 1]
        if "--channel" in argv:
            j = argv.index("--channel")
            if j + 1 < len(argv):
                channel = argv[j + 1]
        path = emit_recipe(name, target=target or None, project=project, channel=channel)
        print(f"recipe → {path}")
        raise SystemExit(0)
    except SystemExit:
        raise
    except Exception:
        traceback.print_exc()
        raise SystemExit(1)


def _main_dashboard(argv: list[str]) -> None:
    try:
        host, port = "127.0.0.1", 8337
        if "--port" in argv:
            i = argv.index("--port")
            if i + 1 < len(argv):
                port = int(argv[i + 1])
        from cli.dashboard_server import run_dashboard
        raise SystemExit(run_dashboard(host=host, port=port))
    except SystemExit:
        raise
    except Exception:
        traceback.print_exc()
        raise SystemExit(1)


def _main_doctor() -> None:
    try:
        raise SystemExit(_diagnose())
    except SystemExit:
        raise
    except Exception:
        traceback.print_exc()
        raise SystemExit(1)


def main(argv: list[str] | None = None) -> None:
    argv = list(sys.argv[1:] if argv is None else argv)
    if "--version" in argv or "-V" in argv:
        print("AgentBus 0.9.1")
        raise SystemExit(0)
    if "--init" in argv or "init" in argv:
        _main_init()
    if "--recipe" in argv:
        _main_recipe(argv)
    if "--dashboard" in argv or "dashboard" in argv:
        _main_dashboard(argv)
    if "--diagnose" in argv or "--doctor" in argv or "doctor" in argv:
        _main_doctor()
    try:
        from core.runtime import Runtime, main as runtime_main
        # Apply feature preset early (AGENTBUS_FEATURE_PRESET / beginner_ru)
        try:
            import os
            preset = (os.getenv("AGENTBUS_FEATURE_PRESET") or "").strip()
            if preset:
                from core.feature_flags import apply_preset
                apply_preset(preset, save=False)
        except Exception:
            pass
        runtime_main()
    except KeyboardInterrupt:
        print("\nостановлено вручную")
    except Exception:
        txt = traceback.format_exc()
        print(txt)
        try:
            (ROOT / "crash.log").write_text(txt, encoding="utf-8")
        except OSError:
            pass
        raise SystemExit(1)


if __name__ == "__main__":
    main()
