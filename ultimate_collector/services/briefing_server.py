#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Local HTTP API (+ optional static UI) for the Wave 1 briefing React app."""

from __future__ import annotations

import argparse
import json
import mimetypes
import threading
import webbrowser
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from typing import Any, Dict, Optional, Tuple
from urllib.parse import parse_qs, urlparse

from ultimate_collector.core.paths import PROJECT_ROOT
from ultimate_collector.services import demo_briefing

DEFAULT_HOST = "127.0.0.1"
DEFAULT_PORT = 5179
WEB_DIST = PROJECT_ROOT / "web" / "dist"


def _json_bytes(payload: Any, status: int = 200) -> Tuple[int, bytes, str]:
    body = json.dumps(payload, ensure_ascii=False).encode("utf-8")
    return status, body, "application/json; charset=utf-8"


def _read_json(handler: BaseHTTPRequestHandler) -> Dict[str, Any]:
    length = int(handler.headers.get("Content-Length") or 0)
    raw = handler.rfile.read(length) if length else b"{}"
    if not raw:
        return {}
    data = json.loads(raw.decode("utf-8"))
    if not isinstance(data, dict):
        raise ValueError("JSON body must be an object")
    return data


def _cors(handler: BaseHTTPRequestHandler) -> None:
    origin = handler.headers.get("Origin") or "*"
    handler.send_header("Access-Control-Allow-Origin", origin)
    handler.send_header("Access-Control-Allow-Methods", "GET, POST, OPTIONS")
    handler.send_header("Access-Control-Allow-Headers", "Content-Type")
    handler.send_header("Vary", "Origin")


def handle_api(method: str, path: str, handler: BaseHTTPRequestHandler) -> Optional[Tuple[int, bytes, str]]:
    parsed = urlparse(path)
    route = parsed.path.rstrip("/") or "/"

    if method == "GET" and route == "/api/health":
        return _json_bytes({"ok": True, "service": "briefing"})

    if method == "GET" and route == "/api/schema":
        return _json_bytes(demo_briefing.schema_payload())

    if method == "GET" and route == "/api/clients":
        return _json_bytes({"clients": demo_briefing.list_briefing_clients()})

    if method == "GET" and route.startswith("/api/briefing/"):
        client_id = route.split("/api/briefing/", 1)[1].strip("/")
        if not client_id:
            return _json_bytes({"error": "client_id required"}, 400)
        data = demo_briefing.load_briefing(client_id)
        if not data:
            return _json_bytes(
                {
                    "client_id": client_id,
                    "exists": False,
                    "answers": demo_briefing.empty_answers(),
                }
            )
        return _json_bytes({"exists": True, **data})

    if method == "POST" and route == "/api/briefing":
        try:
            body = _read_json(handler)
            client_id = str(body.get("client_id") or "").strip()
            answers = body.get("answers") or {}
            if not isinstance(answers, dict):
                raise ValueError("answers must be an object")
            result = demo_briefing.save_briefing(
                client_id,
                {str(k): str(v) for k, v in answers.items()},
            )
            return _json_bytes({"ok": True, **result})
        except FileNotFoundError as exc:
            return _json_bytes({"ok": False, "error": str(exc)}, 404)
        except ValueError as exc:
            return _json_bytes({"ok": False, "error": str(exc)}, 400)
        except Exception as exc:
            return _json_bytes({"ok": False, "error": str(exc)}, 500)

    return None


def resolve_static(url_path: str) -> Optional[Path]:
    """Prefer web/dist (production build); fall back to nothing for API-only + Vite."""
    if not WEB_DIST.is_dir():
        return None
    rel = url_path.split("?", 1)[0]
    if rel in ("", "/"):
        candidate = WEB_DIST / "index.html"
        return candidate if candidate.is_file() else None
    # block path traversal
    clean = rel.lstrip("/").replace("\\", "/")
    if ".." in clean.split("/"):
        return None
    candidate = (WEB_DIST / clean).resolve()
    try:
        candidate.relative_to(WEB_DIST.resolve())
    except ValueError:
        return None
    if candidate.is_file():
        return candidate
    # SPA fallback
    index = WEB_DIST / "index.html"
    return index if index.is_file() else None


class BriefingHandler(BaseHTTPRequestHandler):
    server_version = "UCBriefing/1.0"

    def log_message(self, fmt: str, *args) -> None:
        # quieter local server
        if args and str(args[0]).startswith('"GET /api/health'):
            return
        super().log_message(fmt, *args)

    def _send(self, status: int, body: bytes, content_type: str) -> None:
        self.send_response(status)
        _cors(self)
        self.send_header("Content-Type", content_type)
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        self.wfile.write(body)

    def do_OPTIONS(self) -> None:  # noqa: N802
        self.send_response(204)
        _cors(self)
        self.end_headers()

    def do_GET(self) -> None:  # noqa: N802
        api = handle_api("GET", self.path, self)
        if api is not None:
            self._send(*api)
            return
        static = resolve_static(self.path)
        if static is not None:
            mime = mimetypes.guess_type(str(static))[0] or "application/octet-stream"
            self._send(200, static.read_bytes(), mime)
            return
        # Dev helper page when React build missing
        qs = parse_qs(urlparse(self.path).query)
        if self.path.startswith("/") and not self.path.startswith("/api"):
            msg = (
                "<!doctype html><html><head><meta charset='utf-8'>"
                "<title>Briefing API</title></head><body style='font-family:system-ui;padding:2rem'>"
                "<h1>Briefing API is running</h1>"
                "<p>Start the React UI:</p>"
                "<pre>cd web\nnpm install\nnpm run dev</pre>"
                "<p>Or build once: <code>npm run build</code> then reopen this URL.</p>"
                f"<p>API health: <a href='/api/health'>/api/health</a> · clients query={qs}</p>"
                "</body></html>"
            )
            self._send(200, msg.encode("utf-8"), "text/html; charset=utf-8")
            return
        self._send(*_json_bytes({"error": "not found"}, 404))

    def do_POST(self) -> None:  # noqa: N802
        api = handle_api("POST", self.path, self)
        if api is not None:
            self._send(*api)
            return
        self._send(*_json_bytes({"error": "not found"}, 404))


def serve(host: str = DEFAULT_HOST, port: int = DEFAULT_PORT, open_browser: bool = False) -> None:
    httpd = ThreadingHTTPServer((host, port), BriefingHandler)
    url = f"http://{host}:{port}/"
    print(f"Briefing server: {url}")
    print(f"API schema:      {url}api/schema")
    if WEB_DIST.is_dir():
        print(f"Serving UI from: {WEB_DIST}")
    else:
        print("No web/dist yet — run `cd web && npm install && npm run dev` (Vite proxies API).")
    if open_browser:
        threading.Timer(0.6, lambda: webbrowser.open(url)).start()
    try:
        httpd.serve_forever()
    except KeyboardInterrupt:
        print("\nStopped.")
    finally:
        httpd.server_close()


def main(argv: Optional[list] = None) -> int:
    parser = argparse.ArgumentParser(description="Wave 1 Briefing UI/API server")
    parser.add_argument("--host", default=DEFAULT_HOST)
    parser.add_argument("--port", type=int, default=DEFAULT_PORT)
    parser.add_argument("--open", action="store_true", help="Open browser")
    args = parser.parse_args(argv)
    serve(host=args.host, port=args.port, open_browser=bool(args.open))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
