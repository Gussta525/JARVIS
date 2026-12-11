"""Small, allowlisted Windows actions migrated from the user's Jarvis."""

from __future__ import annotations

import os
import platform
import shutil
import subprocess
from datetime import datetime
from typing import Any

from openjarvis.core.registry import ToolRegistry
from openjarvis.core.types import ToolResult
from openjarvis.tools._stubs import BaseTool, ToolSpec

_APPS = {
    "bloco de notas": ("notepad.exe",),
    "notepad": ("notepad.exe",),
    "calculadora": ("calc.exe",),
    "calculator": ("calc.exe",),
    "explorador": ("explorer.exe",),
    "explorer": ("explorer.exe",),
    "configurações": ("ms-settings:",),
    "configuracoes": ("ms-settings:",),
    "settings": ("ms-settings:",),
    "terminal": ("wt.exe",),
}


@ToolRegistry.register("jarvis_system")
class JarvisSystemTool(BaseTool):
    """Open a small set of approved apps or report local system status."""

    tool_id = "jarvis_system"

    @property
    def spec(self) -> ToolSpec:
        return ToolSpec(
            name="jarvis_system",
            description=(
                "Perform a safe Windows action: open an allowlisted app, report "
                "system status, list high-memory processes, change master volume, "
                "or tell the local date and time. Never use "
                "this tool to run arbitrary commands or shut down the computer."
            ),
            parameters={
                "type": "object",
                "properties": {
                    "action": {
                        "type": "string",
                        "enum": ["open_app", "system_status", "top_processes", "current_time", "set_volume", "volume_up", "volume_down", "mute", "unmute"],
                    },
                    "app": {
                        "type": "string",
                        "enum": sorted(_APPS),
                        "description": "Required only when action is open_app.",
                    },
                    "volume": {
                        "type": "integer",
                        "minimum": 0,
                        "maximum": 100,
                        "description": "Target volume percentage; required for set_volume.",
                    },
                },
                "required": ["action"],
            },
            category="windows",
        )

    def execute(self, **params: Any) -> ToolResult:
        action = str(params.get("action", "")).strip().lower()
        if os.name != "nt":
            return ToolResult(self.tool_id, "Esta ação só funciona no Windows.", False)
        if os.getenv("ENABLE_SYSTEM_ACTIONS", "true").lower() != "true":
            return ToolResult(self.tool_id, "Ações do sistema estão desativadas.", False)

        if action == "open_app":
            app = str(params.get("app", "")).strip().lower()
            command = _APPS.get(app)
            if not command:
                return ToolResult(self.tool_id, "Aplicativo não permitido.", False)
            if command[0].endswith(":"):
                os.startfile(command[0])  # type: ignore[attr-defined]
            elif shutil.which(command[0]):
                subprocess.Popen(command, shell=False)
            else:
                return ToolResult(self.tool_id, f"Não encontrei {app} neste Windows.", False)
            return ToolResult(self.tool_id, f"Abri {app}.")

        if action == "system_status":
            try:
                import psutil

                memory = psutil.virtual_memory()
                disk = psutil.disk_usage(os.environ.get("SystemDrive", "C:") + "\\")
                content = (
                    f"Windows {platform.release()} | CPU: {psutil.cpu_percent(0.2):.0f}% | "
                    f"RAM: {memory.percent:.0f}% | Disco: {disk.percent:.0f}%"
                )
                return ToolResult(self.tool_id, content)
            except Exception as exc:
                return ToolResult(self.tool_id, f"Não consegui consultar o sistema: {exc}", False)

        if action == "top_processes":
            try:
                import psutil

                rows = []
                for proc in psutil.process_iter(["name", "memory_info"]):
                    info = proc.info.get("memory_info")
                    if info:
                        rows.append((proc.info.get("name") or "processo", info.rss / 1048576))
                rows.sort(key=lambda item: item[1], reverse=True)
                summary = "; ".join(f"{name}: {mb:.0f} MB" for name, mb in rows[:5])
                return ToolResult(self.tool_id, "Maiores processos por RAM: " + summary)
            except Exception as exc:
                return ToolResult(self.tool_id, f"Não consegui listar processos: {exc}", False)

        if action in {"set_volume", "volume_up", "volume_down", "mute", "unmute"}:
            try:
                from pycaw.pycaw import AudioUtilities

                endpoint = AudioUtilities.GetSpeakers().EndpointVolume
                current = float(endpoint.GetMasterVolumeLevelScalar())
                if action == "set_volume":
                    target = params.get("volume")
                    if target is None or not 0 <= int(target) <= 100:
                        return ToolResult(self.tool_id, "Informe volume entre 0 e 100.", False)
                    endpoint.SetMasterVolumeLevelScalar(int(target) / 100, None)
                    return ToolResult(self.tool_id, f"Volume ajustado para {int(target)}%.")
                if action in {"volume_up", "volume_down"}:
                    current = min(1.0, current + 0.1) if action == "volume_up" else max(0.0, current - 0.1)
                    endpoint.SetMasterVolumeLevelScalar(current, None)
                    return ToolResult(self.tool_id, f"Volume: {round(current * 100)}%.")
                endpoint.SetMute(1 if action == "mute" else 0, None)
                return ToolResult(self.tool_id, "Som silenciado." if action == "mute" else "Som ativado.")
            except Exception as exc:
                return ToolResult(self.tool_id, f"Não consegui controlar o volume: {exc}", False)

        if action == "current_time":
            return ToolResult(
                self.tool_id,
                datetime.now().astimezone().strftime("%A, %d/%m/%Y, %H:%M"),
            )

        return ToolResult(self.tool_id, "Ação desconhecida.", False)


__all__ = ["JarvisSystemTool"]
