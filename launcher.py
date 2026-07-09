"""Windows launcher used by the packaged desktop application."""

from __future__ import annotations

import os
import shutil
import socket
import sys
import threading
import time
import webbrowser
from pathlib import Path


APP_NAME = "Solutec Image Manager"


def bundled_path(name: str) -> Path:
    root = Path(getattr(sys, "_MEIPASS", Path(__file__).resolve().parent))
    return root / name


def prepare_user_directory() -> Path:
    """Keep mutable files outside the installed program directory."""
    platform_root = os.getenv("LOCALAPPDATA") or os.getenv("XDG_DATA_HOME")
    base = Path(platform_root or (Path.home() / ".local" / "share")) / "SolutecImageManager"
    base.mkdir(parents=True, exist_ok=True)
    (base / "data").mkdir(exist_ok=True)
    (base / "output" / "imagenes_aprobadas").mkdir(parents=True, exist_ok=True)

    env_file = base / ".env"
    if not env_file.exists():
        shutil.copy2(bundled_path(".env.example"), env_file)
    return base


def find_free_port(start: int = 8501, attempts: int = 20) -> int:
    for port in range(start, start + attempts):
        with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as sock:
            try:
                sock.bind(("127.0.0.1", port))
                return port
            except OSError:
                continue
    raise RuntimeError("No se encontró un puerto local libre para iniciar la aplicación.")


def open_browser_when_ready(url: str) -> None:
    time.sleep(2.5)
    webbrowser.open(url)


def main() -> int:
    if sys.version_info < (3, 11):
        raise RuntimeError("Solutec Image Manager requiere Python 3.11 o superior.")
    user_directory = prepare_user_directory()
    os.chdir(user_directory)

    app_path = bundled_path("app.py")
    port = find_free_port()
    url = f"http://127.0.0.1:{port}"
    threading.Thread(
        target=open_browser_when_ready, args=(url,), daemon=True
    ).start()
    sys.argv = [
        "streamlit",
        "run",
        str(app_path),
        "--server.headless=true",
        "--server.address=127.0.0.1",
        f"--server.port={port}",
        "--browser.gatherUsageStats=false",
        "--global.developmentMode=false",
    ]
    from streamlit.web.cli import main as streamlit_main

    return int(streamlit_main() or 0)


if __name__ == "__main__":
    raise SystemExit(main())
