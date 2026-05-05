"""
StudentHelper – Desktop launcher
Starts the FastAPI backend in a background thread then opens
a pywebview window pointing at the local server.

Entry point for PyInstaller (see StudentHelper.spec).
Run directly for desktop mode:  python desktop.py
For browser-based dev mode use: python main.py
"""

import multiprocessing
multiprocessing.freeze_support()   # Must be called early for PyInstaller on Windows

import os
import sys
import socket
import threading
import time
import traceback
from pathlib import Path
from dotenv import load_dotenv


def _env_path() -> Path:
    if getattr(sys, 'frozen', False):
        return Path(sys.executable).parent / ".env"
    return Path(__file__).resolve().parent / ".env"


load_dotenv(_env_path())

APP_NAME = os.environ.get("APP_NAME", "StudentHelper")


# ── Log helpers ───────────────────────────────────────────────────────────────

def _log_dir() -> Path:
    d = Path(os.environ.get("APPDATA", Path.home())) / APP_NAME
    d.mkdir(parents=True, exist_ok=True)
    return d


def _write_error_log(text: str) -> Path:
    log_path = _log_dir() / "startup_error.log"
    log_path.write_text(text, encoding="utf-8")
    return log_path


# ── Server helpers ────────────────────────────────────────────────────────────

_server_error: str | None = None   # Set by _run_server if it crashes


def _run_server(host: str, port: int) -> None:
    global _server_error
    try:
        # PyInstaller with console=False sets sys.stdout/stderr to None.
        # uvicorn's logging setup calls .isatty() on them and crashes.
        if sys.stdout is None:
            sys.stdout = open(os.devnull, 'w')
        if sys.stderr is None:
            sys.stderr = open(os.devnull, 'w')

        import uvicorn
        from main import app  # Explicit import so PyInstaller traces all dependencies

        config = uvicorn.Config(
            app,
            host=host,
            port=port,
            log_level="critical",
            access_log=False,
            use_colors=False,
        )
        uvicorn.Server(config).run()
    except Exception:
        _server_error = traceback.format_exc()
        _write_error_log(_server_error)


def _wait_for_server(host: str, port: int, timeout: float = 15.0) -> bool:
    """Poll until the local server is accepting TCP connections."""
    deadline = time.monotonic() + timeout
    while time.monotonic() < deadline:
        try:
            with socket.create_connection((host, port), timeout=1.0):
                return True
        except OSError:
            time.sleep(0.1)
    return False


# ── Entry point ───────────────────────────────────────────────────────────────

if __name__ == "__main__":
    HOST = "127.0.0.1"   # Localhost only — do not expose to the network
    PORT = int(os.environ.get("APP_PORT", "48000"))

    # ── 1. Start FastAPI in a daemon thread ───────────────────────────────────
    server_thread = threading.Thread(
        target=_run_server,
        args=(HOST, PORT),
        daemon=True,
        name="uvicorn-server",
    )
    server_thread.start()

    # ── 2. Wait until the server is ready ─────────────────────────────────────
    if not _wait_for_server(HOST, PORT):
        log_path = _log_dir() / "startup_error.log"

        if _server_error:
            msg = (
                f"{APP_NAME} failed to start.\n\n"
                f"Error details saved to:\n{log_path}\n\n"
                f"{_server_error[:600]}"
            )
        else:
            msg = (
                f"{APP_NAME} could not start the backend server on port {PORT}.\n\n"
                f"Please make sure no other app is using that port, then try again.\n\n"
                f"Check for details at:\n{log_path}"
            )
            _write_error_log(msg)

        try:
            import ctypes
            ctypes.windll.user32.MessageBoxW(0, msg, f"{APP_NAME} – Startup Error", 0x10)
        except Exception:
            print(f"STARTUP ERROR:\n{msg}", file=sys.stderr)
        sys.exit(1)

    # ── 3. Open the desktop window ────────────────────────────────────────────
    import webview

    window = webview.create_window(       # noqa: F841
        title=f"{APP_NAME} – Student Learning Assistant",
        url=f"http://{HOST}:{PORT}/",
        width=1100,
        height=750,
        min_size=(800, 600),
        resizable=True,
    )
    webview.start(
        gui='edgechromium',
        private_mode=False,   # Must be False — True wipes session cookies on every redirect
    )

    # Window closed → daemon thread dies with the process
    sys.exit(0)
