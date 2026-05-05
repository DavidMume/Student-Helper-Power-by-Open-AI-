"""
StudentHelper – Lightweight client launcher
Opens a pywebview window pointing at the school server (SERVER_URL in .env).

Also starts a mini HTTP server on localhost:8000 to catch the OAuth callback
from Microsoft (Azure AD only allows HTTP for localhost redirect URIs).

No FastAPI, no database, no AI backend — all logic runs on the server PC.
Entry point for StudentHelper_client.exe (see StudentHelper_client.spec).
"""

import multiprocessing
multiprocessing.freeze_support()

import os
import sys
import json
import threading
import urllib.parse
import urllib.request
from http.server import HTTPServer, BaseHTTPRequestHandler
from pathlib import Path
from dotenv import load_dotenv


def _env_path() -> Path:
    if getattr(sys, 'frozen', False):
        return Path(sys.executable).parent / ".env"
    return Path(__file__).resolve().parent / ".env"


load_dotenv(_env_path())

APP_NAME   = os.environ.get("APP_NAME",   "StudentHelper")
SERVER_URL = os.environ.get("SERVER_URL", "").strip()


# ── Mini OAuth callback server ────────────────────────────────────────────────

class _AuthCallbackHandler(BaseHTTPRequestHandler):
    """Catches GET /auth/callback from Microsoft, forwards code to the main server."""

    _server_url: str = ""

    def do_GET(self):  # noqa: N802
        parsed = urllib.parse.urlparse(self.path)
        if parsed.path != "/auth/callback":
            self.send_response(404)
            self.end_headers()
            return

        params = urllib.parse.parse_qs(parsed.query)
        code  = (params.get("code")  or [None])[0]
        state = (params.get("state") or [None])[0]
        error = (params.get("error") or [None])[0]

        if error or not code:
            html = (
                b"<html><head><meta charset='utf-8'/></head><body>"
                b"<h2>Sign-in failed. You can close this window.</h2>"
                b"</body></html>"
            )
        else:
            try:
                payload = json.dumps({"code": code, "state": state}).encode()
                req = urllib.request.Request(
                    f"{self._server_url}/auth/exchange",
                    data=payload,
                    headers={"Content-Type": "application/json"},
                    method="POST",
                )
                urllib.request.urlopen(req, timeout=20)
                html = (
                    b"<html><head><meta charset='utf-8'/>"
                    b"<script>window.close();</script></head><body>"
                    b"<h2>Sign-in successful! You can close this window.</h2>"
                    b"</body></html>"
                )
            except Exception as exc:
                html = (
                    f"<html><head><meta charset='utf-8'/></head><body>"
                    f"<h2>Error forwarding login: {exc}</h2>"
                    f"</body></html>"
                ).encode()

        self.send_response(200)
        self.send_header("Content-Type", "text/html; charset=utf-8")
        self.end_headers()
        self.wfile.write(html)

    def log_message(self, format, *args):  # suppress default request logging
        pass


def _start_auth_callback_server(server_url: str) -> None:
    """Start the mini OAuth callback server in a daemon thread."""
    _AuthCallbackHandler._server_url = server_url
    try:
        httpd = HTTPServer(("127.0.0.1", 8000), _AuthCallbackHandler)
        t = threading.Thread(target=httpd.serve_forever, daemon=True)
        t.start()
    except OSError:
        # Port already in use — OAuth popup flow won't work but app still opens
        pass


# ── Entry point ───────────────────────────────────────────────────────────────

if __name__ == "__main__":
    if not SERVER_URL:
        try:
            import ctypes
            ctypes.windll.user32.MessageBoxW(
                0,
                "SERVER_URL is not set in the .env file.\n\n"
                "Please contact your IT administrator.",
                f"{APP_NAME} – Configuration Error",
                0x10,
            )
        except Exception:
            print("ERROR: SERVER_URL not set in .env", file=sys.stderr)
        sys.exit(1)

    _start_auth_callback_server(SERVER_URL)

    import webview

    window = webview.create_window(       # noqa: F841
        title=f"{APP_NAME} – Student Learning Assistant",
        url=SERVER_URL,
        width=1100,
        height=750,
        min_size=(800, 600),
        resizable=True,
    )
    webview.start(
        gui='edgechromium',
        private_mode=False,   # Must be False — session cookies must survive redirects
    )

    sys.exit(0)
