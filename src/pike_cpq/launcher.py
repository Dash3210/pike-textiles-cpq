"""Standalone desktop launcher for Pike Textiles CPQ (CLI and PyInstaller .exe)."""

from __future__ import annotations

import argparse
import socket
import threading
import time
import webbrowser

import uvicorn

from pike_cpq.api import create_app


def find_available_port(preferred: int = 8765) -> int:
    """Return ``preferred`` if free on localhost, otherwise an OS-assigned free port."""
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as sock:
        try:
            sock.bind(("127.0.0.1", preferred))
        except OSError:
            sock.bind(("127.0.0.1", 0))
        port: int = sock.getsockname()[1]
        return port


def _open_browser_when_ready(url: str, delay_seconds: float = 0.8) -> None:
    time.sleep(delay_seconds)
    webbrowser.open(url)


def main() -> None:
    """Start the local FastAPI server and open the CPQ app in the default browser."""
    parser = argparse.ArgumentParser(
        description="Pike Textiles CPQ Digital Decision Support launcher."
    )
    parser.add_argument("--host", default="127.0.0.1", help="Bind host (default 127.0.0.1)")
    parser.add_argument("--port", type=int, default=8765, help="Preferred port (default 8765)")
    parser.add_argument(
        "--no-browser",
        action="store_true",
        help="Do not automatically open the web browser.",
    )
    args = parser.parse_args()

    port = find_available_port(args.port)
    url = f"http://{args.host}:{port}"

    print("=" * 64)
    print("  Pike Textiles CPQ — Digital Decision Support")
    print(f"  Running locally at: {url}")
    print("  Press Ctrl+C in this window to stop the server.")
    print("=" * 64)

    if not args.no_browser:
        threading.Thread(
            target=_open_browser_when_ready, args=(url,), daemon=True
        ).start()

    app = create_app()
    uvicorn.run(app, host=args.host, port=port, log_level="warning")


if __name__ == "__main__":
    main()
