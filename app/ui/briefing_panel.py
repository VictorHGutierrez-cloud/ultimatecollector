#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Desktop tab: open the React Briefing UI (English)."""

from __future__ import annotations

import subprocess
import sys
import webbrowser
from typing import Callable, Optional

import customtkinter as ctk

from ultimate_collector.services.briefing_server import DEFAULT_HOST, DEFAULT_PORT


class BriefingPanel(ctk.CTkFrame):
    def __init__(
        self,
        master,
        get_client_id: Callable[[], str],
        on_log: Optional[Callable[[str], None]] = None,
        **kwargs,
    ):
        super().__init__(master, **kwargs)
        self.get_client_id = get_client_id
        self.on_log = on_log
        self._proc: Optional[subprocess.Popen] = None

        ctk.CTkLabel(
            self,
            text="Demo Briefing (web UI)",
            font=ctk.CTkFont(size=16, weight="bold"),
        ).pack(anchor="w", padx=12, pady=(16, 6))

        ctk.CTkLabel(
            self,
            text=(
                "The questionnaire lives in a React app (English).\n"
                "1) Start the API  2) Open the UI in your browser  3) Save → copy Cursor prompt."
            ),
            text_color="gray",
            justify="left",
            wraplength=820,
        ).pack(anchor="w", padx=12, pady=(0, 12))

        row = ctk.CTkFrame(self, fg_color="transparent")
        row.pack(fill="x", padx=12, pady=8)

        self.start_btn = ctk.CTkButton(
            row, text="Start briefing server", command=self.start_server
        )
        self.start_btn.pack(side="left", padx=(0, 8))

        self.open_btn = ctk.CTkButton(
            row, text="Open Briefing UI", command=self.open_ui, fg_color="#1f9a6d"
        )
        self.open_btn.pack(side="left", padx=(0, 8))

        self.dev_btn = ctk.CTkButton(
            row, text="Copy dev commands", command=self.copy_dev_commands
        )
        self.dev_btn.pack(side="left")

        self.status = ctk.CTkLabel(
            self,
            text=f"Server URL: http://{DEFAULT_HOST}:{DEFAULT_PORT}/",
            text_color="gray",
            justify="left",
            wraplength=820,
        )
        self.status.pack(anchor="w", padx=12, pady=(8, 16))

        tips = (
            "First time only (in a terminal):\n"
            "  cd web\n"
            "  npm install\n"
            "  npm run dev\n\n"
            "Then keep the Python server running and open http://127.0.0.1:5173/"
        )
        ctk.CTkLabel(self, text=tips, justify="left", text_color="gray", wraplength=820).pack(
            anchor="w", padx=12, pady=(0, 12)
        )

    def _log(self, msg: str) -> None:
        if self.on_log:
            self.on_log(msg)

    def start_server(self) -> None:
        if self._proc is not None and self._proc.poll() is None:
            self.status.configure(text="Server already running.", text_color="green")
            return
        cmd = [
            sys.executable,
            "-m",
            "ultimate_collector.services.briefing_server",
            "--host",
            DEFAULT_HOST,
            "--port",
            str(DEFAULT_PORT),
        ]
        try:
            self._proc = subprocess.Popen(
                cmd,
                cwd=str(__import__("ultimate_collector.core.paths", fromlist=["PROJECT_ROOT"]).PROJECT_ROOT),
                creationflags=getattr(subprocess, "CREATE_NEW_CONSOLE", 0),
            )
            self.status.configure(
                text=f"Started server (PID {self._proc.pid}) at http://{DEFAULT_HOST}:{DEFAULT_PORT}/",
                text_color="green",
            )
            self._log(f"Briefing server started on port {DEFAULT_PORT}")
        except Exception as exc:
            self.status.configure(text=f"Could not start server: {exc}", text_color="orange")

    def open_ui(self) -> None:
        # Prefer Vite dev URL if user followed npm run dev; else API port (serves dist).
        urls = [
            "http://127.0.0.1:5173/",
            f"http://{DEFAULT_HOST}:{DEFAULT_PORT}/",
        ]
        client = (self.get_client_id() or "").strip()
        for url in urls:
            webbrowser.open(url)
            break
        self.status.configure(
            text=(
                f"Opened browser. If the page is blank, run `cd web && npm run dev`.\n"
                f"Selected desktop client: {client or '(none)'}"
            ),
            text_color="green",
        )
        self._log("Opened Briefing UI in browser")

    def copy_dev_commands(self) -> None:
        text = (
            "python -m ultimate_collector.services.briefing_server --open\n"
            "cd web\n"
            "npm install\n"
            "npm run dev\n"
        )
        self.clipboard_clear()
        self.clipboard_append(text)
        self.update()
        self.status.configure(text="Dev commands copied.", text_color="green")

    def set_enabled(self, enabled: bool) -> None:
        state = "normal" if enabled else "disabled"
        self.start_btn.configure(state=state)
        self.open_btn.configure(state=state)
        self.dev_btn.configure(state=state)

    def load_for_current_client(self) -> None:
        # Web UI loads briefing itself; keep hook for app_window.
        cid = (self.get_client_id() or "").strip()
        if cid:
            self.status.configure(
                text=f"Server URL: http://{DEFAULT_HOST}:{DEFAULT_PORT}/  · desktop client: {cid}",
                text_color="gray",
            )
