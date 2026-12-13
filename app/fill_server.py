"""Localhost bridge between SnipKeys and the browser extension.

A desktop app cannot read the fields on a web page — only a browser
extension can. So SnipKeys runs a tiny HTTP server bound to 127.0.0.1
(never the network) and the extension long-polls it:

    app  --queue fill command-->  server  --GET /command-->  extension
    app  <--result report-------  server  <--POST /result--  extension

SECURITY: every endpoint requires the pairing token header
``X-SnipKeys-Token``. Without it, ANY website the user visits could
fetch http://127.0.0.1:47821/profile from JavaScript and steal the
profile. The token is generated locally, shown in Settings, and pasted
once into the extension options. CORS headers are only ever sent back
to browser-extension origins.
"""
from __future__ import annotations

import hmac
import json
import secrets
import threading
import time
import uuid
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import parse_qs, urlparse

from . import __version__

DEFAULT_PORT = 47821
TOKEN_HEADER = "X-SnipKeys-Token"
_EXTENSION_ORIGINS = ("chrome-extension://", "moz-extension://",
                      "safari-web-extension://")


def generate_token() -> str:
    return secrets.token_urlsafe(24)


class FillServer:
    """Thread-safe command queue + result sink behind a token wall.

    profile_provider() -> (profile_dict, overwrite_bool)
    on_result(report_dict) called (from a server thread) per fill result.
    """

    def __init__(self, token: str, port: int = DEFAULT_PORT,
                 profile_provider=lambda: ({}, False),
                 on_result=lambda report: None):
        self.token = token
        self.port = int(port)
        self.profile_provider = profile_provider
        self.on_result = on_result
        self._cond = threading.Condition()
        self._pending: dict | None = None
        self._last_poll_at = 0.0
        self._polling_now = False
        self._httpd: ThreadingHTTPServer | None = None
        self._thread: threading.Thread | None = None
        self.error: str = ""

    # -- lifecycle ---------------------------------------------------------
    def start(self) -> bool:
        if self._httpd is not None:
            return True
        handler = _make_handler(self)
        try:
            self._httpd = ThreadingHTTPServer(("127.0.0.1", self.port), handler)
        except OSError as exc:
            self.error = (f"Could not start the fill server on port {self.port} "
                          f"({exc}). Is another copy of SnipKeys running?")
            self._httpd = None
            return False
        self.port = self._httpd.server_address[1]  # real port (tests use 0)
        self._thread = threading.Thread(target=self._httpd.serve_forever,
                                        kwargs={"poll_interval": 0.2},
                                        daemon=True, name="snipkeys-fill-server")
        self._thread.start()
        return True

    def stop(self) -> None:
        with self._cond:
            self._cond.notify_all()
        if self._httpd is not None:
            self._httpd.shutdown()
            self._httpd.server_close()
            self._httpd = None

    def set_token(self, token: str) -> None:
        self.token = token

    # -- app side ------------------------------------------------------------
    def extension_connected(self, within: float = 40.0) -> bool:
        """True if the extension is polling now or polled very recently."""
        return self._polling_now or (time.monotonic() - self._last_poll_at) < within

    def queue_fill(self, profile: dict, overwrite: bool = False) -> str:
        command = {"id": uuid.uuid4().hex[:12], "type": "fill",
                   "profile": profile, "overwrite": bool(overwrite)}
        with self._cond:
            self._pending = command
            self._cond.notify_all()
        return command["id"]

    # -- extension side (called by handler) ----------------------------------
    def wait_command(self, wait_seconds: float) -> dict | None:
        deadline = time.monotonic() + max(0.0, min(wait_seconds, 30.0))
        with self._cond:
            self._last_poll_at = time.monotonic()
            self._polling_now = True
            try:
                while self._pending is None:
                    remaining = deadline - time.monotonic()
                    if remaining <= 0:
                        return None
                    self._cond.wait(timeout=remaining)
                command, self._pending = self._pending, None
                return command
            finally:
                self._polling_now = False
                self._last_poll_at = time.monotonic()

    def deliver_result(self, payload: dict) -> None:
        try:
            self.on_result(payload)
        except Exception:
            pass  # a broken GUI callback must not kill the server thread


def _make_handler(server: FillServer):
    class Handler(BaseHTTPRequestHandler):
        protocol_version = "HTTP/1.1"
        server_version = "TNetSnipKeys"

        def log_message(self, *args):  # keep the console clean
            pass

        # -- helpers ------------------------------------------------------
        def _origin_allowed(self) -> str | None:
            origin = self.headers.get("Origin") or ""
            return origin if origin.startswith(_EXTENSION_ORIGINS) else None

        def _send_json(self, code: int, obj: dict):
            body = json.dumps(obj).encode("utf-8")
            self.send_response(code)
            self.send_header("Content-Type", "application/json")
            self.send_header("Content-Length", str(len(body)))
            origin = self._origin_allowed()
            if origin:  # CORS for the extension ONLY, never for websites
                self.send_header("Access-Control-Allow-Origin", origin)
                self.send_header("Access-Control-Allow-Headers",
                                 f"Content-Type, {TOKEN_HEADER}")
                self.send_header("Access-Control-Allow-Methods", "GET, POST, OPTIONS")
            self.end_headers()
            self.wfile.write(body)

        def _authorized(self) -> bool:
            supplied = self.headers.get(TOKEN_HEADER) or ""
            return bool(server.token) and hmac.compare_digest(supplied, server.token)

        def _reject(self):
            self._send_json(401, {"ok": False,
                                  "error": "Missing or wrong pairing token. "
                                           "Open SnipKeys → Settings ⚙ and copy "
                                           "the token into the extension options."})

        # -- routes ---------------------------------------------------------
        def do_OPTIONS(self):
            if self._origin_allowed():
                self._send_json(200, {"ok": True})
            else:
                self._send_json(403, {"ok": False, "error": "Forbidden origin."})

        def do_GET(self):
            parsed = urlparse(self.path)
            if not self._authorized():
                return self._reject()
            if parsed.path == "/health":
                return self._send_json(200, {"ok": True, "app": "TNet SnipKeys",
                                             "version": __version__})
            if parsed.path == "/profile":
                profile, overwrite = server.profile_provider()
                return self._send_json(200, {"profile": profile,
                                             "overwrite": bool(overwrite)})
            if parsed.path == "/command":
                wait = parse_qs(parsed.query).get("wait", ["25"])[0]
                try:
                    wait_seconds = float(wait)
                except ValueError:
                    wait_seconds = 25.0
                command = server.wait_command(wait_seconds)
                return self._send_json(200, {"command": command})
            return self._send_json(404, {"ok": False, "error": "Unknown path."})

        def do_POST(self):
            parsed = urlparse(self.path)
            if not self._authorized():
                return self._reject()
            if parsed.path != "/result":
                return self._send_json(404, {"ok": False, "error": "Unknown path."})
            try:
                length = int(self.headers.get("Content-Length") or 0)
            except ValueError:
                length = 0
            raw = self.rfile.read(min(length, 1_000_000)) if length else b"{}"
            try:
                payload = json.loads(raw.decode("utf-8") or "{}")
            except ValueError:
                return self._send_json(400, {"ok": False, "error": "Bad JSON."})
            server.deliver_result(payload)
            return self._send_json(200, {"ok": True})

    return Handler


def format_fill_report(report: dict) -> str:
    """One friendly line for ALO/status from an extension report."""
    if not isinstance(report, dict):
        return "Fill finished, but the report was unreadable."
    if report.get("error"):
        return f"Couldn't fill this page: {report['error']}"
    filled = report.get("filled") or []
    skipped = report.get("skipped") or []
    no_value = report.get("noValue") or []
    parts = [f"Filled {len(filled)} field{'s' if len(filled) != 1 else ''}"]
    if filled:
        parts[0] += " (" + ", ".join(
            str(f.get("label") or f.get("key")) for f in filled[:6]) + \
            (", …" if len(filled) > 6 else "") + ")"
    already = [s for s in skipped if s.get("reason") == "already-filled"]
    if already:
        parts.append(f"skipped {len(already)} already filled")
    other_skip = [s for s in skipped if s.get("reason") != "already-filled"]
    if other_skip:
        parts.append(f"couldn't set {len(other_skip)}")
    if no_value:
        labels = ", ".join(str(f.get("label") or f.get("key")) for f in no_value[:5])
        parts.append(f"your profile has no value for: {labels}")
    return " · ".join(parts) + "."
