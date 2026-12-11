"""Run a small, local Windows wake-word listener for the Jarvis GUI."""

from __future__ import annotations

import ctypes
import logging
import os
import subprocess
import time
from pathlib import Path

import numpy as np
import sounddevice as sd

logger = logging.getLogger("openjarvis.wake_listener")
_SAMPLE_RATE = 16_000
_FRAME_SAMPLES = 1_280  # 80 ms, as expected by openWakeWord
_WAKE_THRESHOLD = 0.5
_COOLDOWN_SECONDS = 8


def _single_instance_mutex():
    """Keep repeated launcher runs from creating multiple microphone listeners."""
    if not hasattr(ctypes, "windll"):
        return None
    kernel32 = ctypes.WinDLL("kernel32", use_last_error=True)
    create_mutex = kernel32.CreateMutexW
    create_mutex.argtypes = [ctypes.c_void_p, ctypes.c_int, ctypes.c_wchar_p]
    create_mutex.restype = ctypes.c_void_p
    handle = create_mutex(None, True, "Local\\OpenJarvisWakeListener")
    if ctypes.get_last_error() == 183:
        kernel32.CloseHandle(handle)
        return False
    return handle


def _desktop_executable() -> Path | None:
    configured = os.environ.get("OPENJARVIS_DESKTOP_EXE", "")
    candidates = [Path(configured)] if configured else []
    local_app_data = Path(os.environ.get("LOCALAPPDATA", ""))
    candidates.append(local_app_data / "OpenJarvis" / "openjarvis-desktop.exe")
    return next((path for path in candidates if path.is_file()), None)


def _open_desktop() -> None:
    """Show the installed native OpenJarvis window, without opening a browser."""
    executable = _desktop_executable()
    if executable is None:
        logger.error("OpenJarvis Desktop executable was not found.")
        return

    import psutil

    pids = {
        proc.pid
        for proc in psutil.process_iter(["name"])
        if (proc.info.get("name") or "").lower() == executable.name.lower()
    }
    if pids:
        user32 = ctypes.WinDLL("user32", use_last_error=True)
        get_pid = user32.GetWindowThreadProcessId
        get_pid.argtypes = [ctypes.c_void_p, ctypes.POINTER(ctypes.c_ulong)]
        enum_proc = ctypes.WINFUNCTYPE(ctypes.c_bool, ctypes.c_void_p, ctypes.c_void_p)

        def restore_window(hwnd, _):
            window_pid = ctypes.c_ulong()
            get_pid(hwnd, ctypes.byref(window_pid))
            if window_pid.value in pids:
                user32.ShowWindow(hwnd, 9)  # SW_RESTORE
                user32.SetForegroundWindow(hwnd)
                return False
            return True

        user32.EnumWindows(enum_proc(restore_window), 0)
    else:
        subprocess.Popen([str(executable)], close_fds=True)


def main() -> None:
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")
    mutex = _single_instance_mutex()
    if mutex is False:
        logger.info("Wake listener already running.")
        return

    import openwakeword
    from openwakeword.model import Model

    logger.info("Preparing the local Hey Jarvis wake-word model.")
    openwakeword.utils.download_models(model_names=["hey_jarvis_v0.1"])
    model = Model(wakeword_models=["hey_jarvis_v0.1"], inference_framework="onnx")
    logger.info("Listening locally for Hey Jarvis.")

    last_activation = 0.0
    try:
        with sd.RawInputStream(
            samplerate=_SAMPLE_RATE,
            blocksize=_FRAME_SAMPLES,
            dtype="int16",
            channels=1,
        ) as stream:
            while True:
                audio, overflowed = stream.read(_FRAME_SAMPLES)
                if overflowed:
                    logger.debug("Audio input overflowed; continuing.")
                scores = model.predict(np.frombuffer(audio, dtype=np.int16))
                score = max((float(value) for value in scores.values()), default=0.0)
                now = time.monotonic()
                if score >= _WAKE_THRESHOLD and now - last_activation >= _COOLDOWN_SECONDS:
                    last_activation = now
                    logger.info("Wake word detected; opening Jarvis.")
                    _open_desktop()
    except KeyboardInterrupt:
        logger.info("Wake listener stopped.")
    finally:
        if mutex:
            kernel32 = ctypes.WinDLL("kernel32", use_last_error=True)
            kernel32.ReleaseMutex.argtypes = [ctypes.c_void_p]
            kernel32.CloseHandle.argtypes = [ctypes.c_void_p]
            kernel32.ReleaseMutex(mutex)
            kernel32.CloseHandle(mutex)


if __name__ == "__main__":
    main()
