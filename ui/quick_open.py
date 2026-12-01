# -*- coding: utf-8 -*
"""Ctrl+P Quick Open dialog (extracted from main_window)."""
from __future__ import annotations


def open_quick_open(host) -> None:
    """Ctrl+P — filter project files and open in editor."""
    try:
        root = host._current_project_root()
    except Exception:
        root = ""
    if not root:
        try:
            if getattr(host, "palette", None):
                host.palette.open()
        except Exception:
            pass
        return
    try:
        import customtkinter as ctk
    except Exception:
        return
    win = ctk.CTkToplevel(host)
    win.title("Quick Open")
    win.geometry("480x360")
    win.attributes("-topmost", True)
    entry = ctk.CTkEntry(win, placeholder_text="filter files…")
    entry.pack(fill="x", padx=8, pady=8)
    box = ctk.CTkTextbox(win, font=ctk.CTkFont(family="Consolas", size=12))
    box.pack(fill="both", expand=True, padx=8, pady=4)
    files: list[str] = []
    try:
        from app.files_service import FilesService
        files = FilesService(root).list_files_flat(max_files=1500)
    except Exception as exp:
        box.insert("1.0", f"error: {exp}")
    recent: list[str] = []
    try:
        ed = getattr(host, "editor", None)
        if ed is not None and hasattr(ed, "recent_files"):
            recent = [p for p in ed.recent_files() if p in files or True][:8]
    except Exception:
        recent = []
    rest = [f for f in files if f not in recent]
    ordered = recent + rest
    shown: list[str] = list(ordered[:80])
    host._qo_recent = set(recent)

    def render(items: list[str]) -> None:
        box.delete("1.0", "end")
        rec = getattr(host, "_qo_recent", set()) or set()
        lines = []
        for it in items:
            lines.append(("⏱ " if it in rec else "   ") + it)
        box.insert("1.0", "\n".join(lines) if lines else "(no matches)")

    render(shown)

    def on_filter(_e=None) -> None:
        q = (entry.get() or "").strip().lower().replace("\\", "/")
        if not q:
            shown[:] = files[:80]
        else:
            shown[:] = [f for f in files if q in f.lower()][:80]
        render(shown)

    def open_sel(_e=None) -> None:
        try:
            line = box.get("insert linestart", "insert lineend").strip()
        except Exception:
            line = shown[0] if shown else ""
        if not line or line.startswith("("):
            return
        if line.startswith("⏱ "):
            line = line[2:].strip()
        else:
            line = line.strip()
        try:
            host._open_in_editor(line)
        except Exception:
            pass
        try:
            win.destroy()
        except Exception:
            pass

    entry.bind("<KeyRelease>", on_filter)
    entry.bind("<Return>", open_sel)
    box.bind("<Double-Button-1>", open_sel)
    box.bind("<Return>", open_sel)
    try:
        entry.focus_set()
    except Exception:
        pass
    host._term("ui", "quick open")
