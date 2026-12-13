"""Hands file paths to the Triton that is already running.

Explorer launches one process per right-click, and the hotkey launcher may be
started twice; without this, every invocation would open its own window. The
first process to start listens on a loopback port and writes the port plus a
random token to a file in the user's own app-data folder. Later processes read
that file, hand over their paths and exit.

Loopback only, and the token means another process cannot drive this one just
by guessing a port number.
"""

from __future__ import annotations

import json
import secrets
import socket
import threading
from pathlib import Path

from app.utils.paths import app_data_dir

_HOST = "127.0.0.1"
_TIMEOUT = 2.0
_LIMIT = 1 << 20  # a selection of paths, never a payload


def _endpoint_file(endpoint: Path | None = None) -> Path:
    return endpoint or app_data_dir() / "agent.endpoint"


def send(action: str = "ping", endpoint: Path | None = None, **payload) -> bool:
    """Send one command to the running instance. False if there isn't one.

    Actions: "ping" (just asks whether it is alive), "open" (with paths),
    "reload" (re-read settings.json) and "quit".
    """
    try:
        port_s, token = _endpoint_file(endpoint).read_text(encoding="utf-8").split("\n", 1)
        port = int(port_s)
    except (OSError, ValueError):
        return False
    try:
        with socket.create_connection((_HOST, port), timeout=_TIMEOUT) as sock:
            sock.sendall(json.dumps(
                {"token": token.strip(), "action": action, **payload}
            ).encode("utf-8") + b"\n")
            sock.settimeout(_TIMEOUT)
            return sock.recv(16).strip() == b"OK"
    except OSError:
        return False


class Server:
    """Listens for commands from later launches.

    `on_message(action, payload)` runs on a worker thread, so the callback is
    expected to hop back to the UI thread itself.
    """

    def __init__(self, on_message, endpoint: Path | None = None):
        self._on_message = on_message
        self._endpoint = _endpoint_file(endpoint)
        self._sock = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
        self._sock.bind((_HOST, 0))
        self._sock.listen(8)
        self._token = secrets.token_urlsafe(24)
        self._running = True
        self._endpoint.write_text(f"{self._sock.getsockname()[1]}\n{self._token}", encoding="utf-8")
        threading.Thread(target=self._serve, daemon=True).start()

    def _serve(self) -> None:
        while self._running:
            try:
                conn, _ = self._sock.accept()
            except OSError:
                return
            with conn:
                try:
                    conn.settimeout(_TIMEOUT)
                    data = b""
                    while b"\n" not in data and len(data) < _LIMIT:
                        chunk = conn.recv(4096)
                        if not chunk:
                            break
                        data += chunk
                    msg = json.loads(data.decode("utf-8"))
                    if msg.get("token") != self._token:
                        continue
                    conn.sendall(b"OK")
                except (OSError, ValueError, UnicodeDecodeError):
                    continue
            action = msg.get("action")
            if not isinstance(action, str):
                continue
            try:
                self._on_message(action, msg)
            except Exception:  # noqa: BLE001 - a bad hand-off must not kill the listener
                pass

    def close(self) -> None:
        self._running = False
        try:
            self._sock.close()
        finally:
            try:
                self._endpoint.unlink()
            except OSError:
                pass
