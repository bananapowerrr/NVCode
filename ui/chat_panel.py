# -*- coding: utf-8 -*-
"""Chat: отправка задач в file-bus (channels/*/incoming)."""
from __future__ import annotations

import json
import uuid
from datetime import datetime, timezone
from pathlib import Path
from typing import Callable

import customtkinter as ctk

from ui.paths import agentbus_root, ensure_sys_path

from ui.i18n_ui import t as _t

# Токены темы на уровне модуля: раньше они импортировались внутри
# отдельных методов, и токен, нужный другому методу, давал NameError.
from ui.theme import (
    ACCENT,
    DANGER,
    INFO,
    KIND_COLORS,
    SUCCESS,
    TEXT,
    TEXT_DIM,
    apply_frame,
    configure_textbox,
    kind_badge,
)


class ChatPanel(ctk.CTkFrame):

    _PHASE_RU = {
        "desktop_claim": "принята из чата",
        "prepare": "подготовка",
        "context": "контекст / память",
        "cache_skills": "кэш и навыки",
        "worker": "воркер / модель",
        "verify": "проверка",
        "process": "обработка",
    }
    def __init__(
        self,
        parent,
        *,
        get_project: Callable[[], str],
        get_channel: Callable[[], str] | None = None,
        on_sent: Callable[[str], None] | None = None,
        on_command: Callable[[str], bool] | None = None,
        get_editor_context: Callable[[], dict] | None = None,
    ):
        super().__init__(parent)
        try:
            from ui.theme import BG, BORDER
            apply_frame(self, role="panel")
            self._theme_ok = True
        except Exception:
            self._theme_ok = False
        self.get_project = get_project
        self.get_channel = get_channel or (lambda: "gpt")
        self.on_sent = on_sent
        self.on_command = on_command
        self.get_editor_context = get_editor_context
        self._files: list[str] = []
        self._pending_ids: set[str] = set()
        self._notified_processing: set[str] = set()
        self._last_phase: dict[str, str] = {}
        self._last_attempts: dict[str, int] = {}
        self._notified_deferred: set[str] = set()
        self._session_id: str | None = None
        self._ensure_session()

        self.history = ctk.CTkTextbox(self, state="disabled", wrap="word")
        configure_textbox(self.history, role="history")
        self.history.pack(fill="both", expand=True, padx=12, pady=(12, 4))
        # Live phase / status under transcript
        try:
            from ui.status_labels import phase_label as _phase_lbl
            _ready = _phase_lbl("ready")
        except Exception:
            _ready = _t("chat_ready", default="Готов к задаче")
        self.phase_label = ctk.CTkLabel(
            self,
            text=_ready,
            anchor="w",
            text_color="gray",
            font=ctk.CTkFont(size=11),
        )
        self.phase_label.pack(fill="x", padx=14, pady=(0, 2))


        self._proposal_frame = ctk.CTkFrame(self, fg_color=("gray85", "gray25"))
        self._proposal_label = ctk.CTkLabel(
            self._proposal_frame, text="", anchor="w", justify="left", wraplength=480
        )
        self._proposal_label.pack(side="left", fill="x", expand=True, padx=8, pady=6)
        ctk.CTkButton(self._proposal_frame, text=_t("skill_accept", default="Создать"), width=80, command=self._accept_proposal).pack(side="right", padx=4, pady=6)
        ctk.CTkButton(self._proposal_frame, text=_t("skill_skip", default="Пропустить"), width=90, command=self._dismiss_proposal).pack(side="right", padx=4, pady=6)
        self._proposal: dict | None = None
        # hidden until proposal

        files_row = ctk.CTkFrame(self, fg_color="transparent")
        files_row.pack(fill="x", padx=8, pady=2)
        ctk.CTkLabel(files_row, text=_t("files_label", default="Файлы:")).pack(side="left")
        self.files_label = ctk.CTkLabel(files_row, text=_t("files_none", default="(нет) · drag&drop сюда"), text_color="gray", anchor="w")
        self.files_label.pack(side="left", fill="x", expand=True, padx=6)
        ctk.CTkButton(files_row, text=_t("btn_add_file", default="+ файл"), width=80, command=self._add_file).pack(side="right", padx=2)
        ctk.CTkButton(files_row, text=_t("btn_clear_files", default="очистить"), width=80, command=self._clear_files).pack(side="right")

        tmpl_row = ctk.CTkFrame(self, fg_color="transparent")
        tmpl_row.pack(fill="x", padx=8, pady=2)
        ctk.CTkLabel(tmpl_row, text=_t("template_label", default="Шаблон:")).pack(side="left")
        self._templates = self._load_templates()
        names = ["—"] + sorted(self._templates.keys())
        self.template_var = ctk.StringVar(value="—")
        ctk.CTkOptionMenu(
            tmpl_row, variable=self.template_var, values=names,
            command=self._apply_template, width=180,
        ).pack(side="left", padx=6)

        recipe_row = ctk.CTkFrame(self, fg_color="transparent")
        recipe_row.pack(fill="x", padx=8, pady=2)
        ctk.CTkLabel(recipe_row, text="Рецепт:").pack(side="left")
        self._recipe_names = self._load_recipe_names()
        self.recipe_var = ctk.StringVar(value="—")
        ctk.CTkOptionMenu(
            recipe_row, variable=self.recipe_var, values=self._recipe_names,
            width=180,
        ).pack(side="left", padx=6)
        ctk.CTkButton(
            recipe_row, text="Запустить", width=100,
            command=self._run_recipe,
        ).pack(side="left", padx=4)

        # Drop target hint frame
        self.drop_zone = ctk.CTkFrame(self, height=24, fg_color="transparent")
        self.drop_zone.pack(fill="x", padx=12, pady=0)
        # Quick prompts
        self.quick_row = ctk.CTkFrame(self, fg_color="transparent")
        self.quick_row.pack(fill="x", padx=12, pady=(4, 0))
        for label, prompt in (
            (_t("quick_refactor", default="Рефакторинг"), "проведи рефакторинг выбранных файлов, убери дубли"),
            (_t("quick_tests", default="Тесты"), "напиши unit-тесты pytest для указанных модулей"),
            (_t("quick_explain", default="Объясни"), "кратко объясни что делает этот код"),
            (_t("quick_types", default="Типы"), "добавь type hints в указанные файлы"),
        ):
            ctk.CTkButton(
                self.quick_row,
                text=label,
                width=90,
                height=24,
                fg_color="transparent",
                border_width=1,
                font=ctk.CTkFont(size=11),
                command=lambda p=prompt: self._fill_prompt(p),
            ).pack(side="left", padx=2)

        self.drop_zone.pack_propagate(False)
        ctk.CTkLabel(self.drop_zone, text=_t("drop_hint", default="Перетащите файлы сюда · @упоминание · /команды"), text_color="gray").pack()

        # Composer: multi-line input + primary action
        bottom = ctk.CTkFrame(self, corner_radius=8)
        # Раньше здесь стоял хардкод-фолбэк ("#0078d4", "#858585") на случай
        # ImportError из ui.theme. Функции apply_frame/configure_textbox теперь
        # реализованы, а тема — единый источник цвета, поэтому подставлять
        # палитру в обход неё нельзя.
        apply_frame(bottom, role="elevated")
        bottom.pack(fill="x", padx=12, pady=(4, 12))

        hint = ctk.CTkLabel(
            bottom,
            text=_t("composer_hint", default="Ctrl+Enter — отправить · @файл · /help · рецепты справа"),
            text_color=TEXT_DIM,
            anchor="w",
            font=ctk.CTkFont(size=11),
        )
        hint.pack(fill="x", padx=10, pady=(6, 0))

        self._mention_popup = None
        self.input = ctk.CTkTextbox(bottom, height=100)
        configure_textbox(self.input, role="composer")
        self.input.pack(side="left", fill="both", expand=True, padx=(10, 8), pady=8)

        btn_col = ctk.CTkFrame(bottom, fg_color="transparent")
        btn_col.pack(side="right", padx=(0, 8), pady=8)
        self.send_btn = ctk.CTkButton(
            btn_col,
            text=_t("send", default="Отправить"),
            command=self.send_task,
            width=100,
            height=36,
            fg_color=ACCENT,
            font=ctk.CTkFont(size=13, weight="bold"),
        )
        self.send_btn.pack(pady=4)
        ctk.CTkButton(btn_col, text=_t("copy", default="Копировать"), command=self.copy_last_agent, width=100, height=28, fg_color="transparent", border_width=1).pack(pady=2)
        ctk.CTkButton(btn_col, text=_t("why_btn", default="Почему?"), command=self.show_last_explanation, width=100, height=28, fg_color="transparent", border_width=1).pack(pady=2)
        self._last_agent = ""
        self._last_explanation: dict | None = None

        self.bind_all("<Control-Return>", lambda e: self.send_task())
        self.input.bind("<KeyRelease>", self._on_input_key)
        self.bind_all("<Control-l>", lambda e: self._clear_history())
        self.bind_all("<Control-Shift-F>", lambda e: self._add_file())

        # Tk DnD if available (tkinterdnd2); else parse paths pasted with file:// 
        self._setup_dnd()
        self.after(2000, self._poll_task_results)
        self.after(5000, self._maybe_notify_update)
        self.after(7000, self._maybe_notify_night)

    def _setup_dnd(self) -> None:
        try:
            from tkinterdnd2 import DND_FILES  # type: ignore
        except Exception:
            # Fallback: detect file:// or absolute paths on paste is enough
            self.input.bind("<<Paste>>", self._on_paste_paths)
            return
        try:
            for w in (self, self.history, self.input, self.drop_zone):
                w.drop_target_register(DND_FILES)
                w.dnd_bind("<<Drop>>", self._on_drop)
        except Exception:
            self.input.bind("<<Paste>>", self._on_paste_paths)

    def _on_drop(self, event) -> None:
        data = getattr(event, "data", "") or ""
        paths = self._parse_drop_paths(data)
        self._add_path_list(paths)

    def _on_paste_paths(self, event=None):
        # let default paste happen; after a tick scan for path-like lines
        self.after(50, self._scrape_paths_from_input)
        return None

    def _scrape_paths_from_input(self) -> None:
        text = self.input.get("1.0", "end")
        found = []
        for line in text.splitlines():
            s = line.strip().strip('"')
            if not s:
                continue
            if s.startswith("file:///"):
                s = s[8:]
            p = Path(s)
            if p.is_file():
                found.append(p)
        if found:
            self._add_path_list(found)

    @staticmethod
    def _parse_drop_paths(data: str) -> list[Path]:
        # Tcl list style {C:\path with spaces\a.py} C:\other.py
        out: list[Path] = []
        token = ""
        brace = False
        for ch in data:
            if ch == "{":
                brace = True
                token = ""
                continue
            if ch == "}":
                brace = False
                if token:
                    out.append(Path(token))
                token = ""
                continue
            if ch in " \t\n" and not brace:
                if token:
                    out.append(Path(token))
                    token = ""
                continue
            token += ch
        if token:
            out.append(Path(token))
        return [p for p in out if str(p).strip()]

    def _add_path_list(self, paths: list[Path]) -> None:
        """Add project-relative files and/or absolute attachments (images, docs)."""
        if not hasattr(self, "_attach_abs"):
            self._attach_abs = []
        ensure_sys_path()
        project = (self.get_project() or "").strip()
        root = None
        if project:
            try:
                from core.config import resolve_project
                root = resolve_project(project)
            except Exception:
                root = None
        for path in paths:
            path = Path(path)
            if not path.exists() or not path.is_file():
                continue
            try:
                abs_p = str(path.resolve())
            except OSError:
                abs_p = str(path)
            if abs_p not in self._attach_abs:
                self._attach_abs.append(abs_p)
            rel = abs_p
            if root is not None:
                try:
                    rel = str(path.resolve().relative_to(Path(root).resolve()))
                except Exception:
                    rel = path.name
            if rel not in self._files:
                self._files.append(rel)
        self._refresh_files_label()
        if paths:
            n_img = sum(
                1 for p in self._attach_abs
                if Path(p).suffix.lower() in {".png", ".jpg", ".jpeg", ".gif", ".webp", ".bmp"}
            )
            extra = f" (изобр.: {n_img})" if n_img else ""
            self.append("System", f"Файлы/вложения: {len(self._files)} шт.{extra}")

    def _refresh_files_label(self) -> None:
        if not self._files:
            self.files_label.configure(text="(нет) · drag&drop / +файл", text_color="gray")
        else:
            self.files_label.configure(
                text=", ".join(self._files[:10]) + (f" (+{len(self._files)-10})" if len(self._files) > 10 else ""),
                text_color=("gray90", "gray20"),
            )

    def _add_file(self) -> None:
        try:
            from tkinter import filedialog
        except Exception:
            self.append("System", "filedialog недоступен")
            return
        paths = filedialog.askopenfilenames(
            title="Файлы / изображения / документы",
            filetypes=[
                ("All", "*.*"),
                ("Images", "*.png;*.jpg;*.jpeg;*.gif;*.webp"),
                ("Code", "*.py;*.js;*.ts;*.json;*.yaml;*.md"),
            ],
        )
        self._add_path_list([Path(p) for p in paths])

    def _clear_files(self) -> None:
        self._files.clear()
        if hasattr(self, "_attach_abs"):
            self._attach_abs.clear()
        self._refresh_files_label()

    def _clear_history(self) -> None:
        self.history.configure(state="normal")
        self.history.delete("1.0", "end")
        self.history.configure(state="disabled")

    def clear_history(self) -> None:
        """Public: clear chat transcript."""
        self._clear_history()

    def track_pending(self, task_id: str) -> None:
        """Public: mark task id as pending in the chat UI tracker."""
        if task_id:
            self._pending_ids.add(str(task_id))

    def focus_input(self) -> None:
        """Public: focus the composer textbox."""
        try:
            self.input.focus_force()
        except Exception:
            pass

    @staticmethod
    def _format_markdown(text: str) -> str:
        """Лёгкое упрощение markdown для текстового виджета (без HTML)."""
        import re
        t = text or ""
        # fenced code → indent
        def fence(m):
            body = m.group(2) or ""
            lines = ["    " + ln for ln in body.strip("\n").splitlines()]
            return "\n" + "\n".join(lines) + "\n"
        t = re.sub(r"```(\w+)?\n(.*?)```", fence, t, flags=re.S)
        t = re.sub(r"`([^`]+)`", r"‹\1›", t)
        t = re.sub(r"\*\*([^*]+)\*\*", r"【\1】", t)
        t = re.sub(r"(?m)^###\s+(.+)$", r"▸ \1", t)
        t = re.sub(r"(?m)^##\s+(.+)$", r"▸▸ \1", t)
        t = re.sub(r"(?m)^#\s+(.+)$", r"▸▸▸ \1", t)
        return t

    def append(self, who: str, text: str, *, kind: str | None = None) -> None:
        self.history.configure(state="normal")

        try:
            self.history.tag_config("user", foreground=INFO)
            self.history.tag_config("agent", foreground=TEXT)
            self.history.tag_config("system", foreground=TEXT_DIM)
            self.history.tag_config("error", foreground=DANGER)
            self.history.tag_config("done", foreground=SUCCESS)
            for k, col in KIND_COLORS.items():
                self.history.tag_config(f"kind_{k}", foreground=col)
        except Exception:
            pass
        ts = datetime.now().strftime("%H:%M:%S")
        body = self._format_markdown(text) if who in ("Agent", "System") else text
        badge = ""
        k = (kind or "").lower()
        if k:
            badge = f" [{k}]"
        line = f"[{ts}] {who}{badge}: {body}\n"
        tag = {
            "User": "user",
            "Agent": "agent",
            "System": "system",
        }.get(who, "system")
        if k == "error":
            tag = "error"
        elif k == "done":
            tag = "done"
        elif k and f"kind_{k}" in KIND_COLORS:
            tag = f"kind_{k}"
        try:
            self.history.insert("end", line, tag)
        except Exception:
            self.history.insert("end", line)
        self.history.see("end")
        self.history.configure(state="disabled")
        if who == "Agent":
            self._last_agent = text
