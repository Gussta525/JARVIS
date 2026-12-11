"""Small Windows tray launcher for the native OpenJarvis desktop app."""

from __future__ import annotations

import os
import subprocess
import sys
import threading
from pathlib import Path

import pystray
from PIL import Image, ImageDraw

_CREATE_NO_WINDOW = getattr(subprocess, "CREATE_NO_WINDOW", 0)


def _repo_root() -> Path:
    base = Path(sys.executable).resolve().parent if getattr(sys, "frozen", False) else Path(__file__).resolve().parent
    for candidate in (base, base.parent):
        if (candidate / "pyproject.toml").is_file() and (candidate / "Start-Jarvis.ps1").is_file():
            return candidate
    raise FileNotFoundError("Coloque Jarvis.exe na pasta OpenJarvis, ou dentro de OpenJarvis\\dist.")


def _key_is_configured(env_file: Path) -> bool:
    try:
        return any(
            line.split("=", 1)[1].strip().strip("\"'")
            for line in env_file.read_text(encoding="utf-8-sig").splitlines()
            if line.strip().startswith("NIM_API_KEY=") and "=" in line
        )
    except OSError:
        return False


def _show_error(message: str) -> None:
    if os.name == "nt":
        import ctypes

        ctypes.windll.user32.MessageBoxW(None, message, "Jarvis", 0x10)


def _tray_image() -> Image.Image:
    image = Image.new("RGBA", (64, 64), (10, 18, 24, 255))
    draw = ImageDraw.Draw(image)
    draw.rounded_rectangle((3, 3, 61, 61), radius=15, fill=(0, 224, 242, 255))
    draw.text((20, 15), "J", fill=(5, 18, 24, 255))
    return image


def _start_background(icon: pystray.Icon, repo: Path) -> None:
    powershell = os.path.join(os.environ.get("WINDIR", r"C:\Windows"), "System32", "WindowsPowerShell", "v1.0", "powershell.exe")
    script = repo / "Start-Jarvis.ps1"
    result = subprocess.run(
        [powershell, "-NoProfile", "-ExecutionPolicy", "Bypass", "-File", str(script)],
        cwd=repo,
        creationflags=_CREATE_NO_WINDOW,
        capture_output=True,
        text=True,
    )
    if result.returncode:
        details = (result.stderr or result.stdout or "Confira os logs em %LOCALAPPDATA%\\OpenJarvis.").strip()
        _show_error("Não consegui iniciar o Jarvis.\n\n" + details[-1200:])


def _open_native_app() -> None:
    executable = Path(os.environ.get("LOCALAPPDATA", "")) / "OpenJarvis" / "openjarvis-desktop.exe"
    if executable.is_file():
        subprocess.Popen([str(executable)])
    else:
        _show_error("O aplicativo OpenJarvis Desktop não foi encontrado. Reinstale o OpenJarvis Desktop.")


def main() -> None:
    repo = _repo_root()
    env_file = repo / ".env"
    if not _key_is_configured(env_file):
        _show_error(f"Configure uma chave NVIDIA nova em NIM_API_KEY no arquivo:\n{env_file}")
        return

    icon = pystray.Icon(
        "Jarvis",
        _tray_image(),
        "Jarvis — iniciando em segundo plano",
        menu=pystray.Menu(
            pystray.MenuItem("Abrir OpenJarvis", lambda *_: _open_native_app()),
            pystray.MenuItem(
                "Parar Jarvis",
                lambda current, _: threading.Thread(
                    target=lambda: _start_background_stop(current, repo), daemon=True
                ).start(),
            ),
        ),
    )
    threading.Thread(target=_start_background, args=(icon, repo), daemon=True).start()
    icon.run()


def _start_background_stop(icon: pystray.Icon, repo: Path) -> None:
    powershell = os.path.join(os.environ.get("WINDIR", r"C:\Windows"), "System32", "WindowsPowerShell", "v1.0", "powershell.exe")
    subprocess.run(
        [powershell, "-NoProfile", "-ExecutionPolicy", "Bypass", "-File", str(repo / "Stop-Jarvis.ps1")],
        cwd=repo,
        creationflags=_CREATE_NO_WINDOW,
        capture_output=True,
        text=True,
    )
    icon.stop()


if __name__ == "__main__":
    main()
