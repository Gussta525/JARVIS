"""Windows-native SAPI text-to-speech backend via pyttsx3."""

from __future__ import annotations

import os
import tempfile
import threading
from pathlib import Path
from typing import Any, Dict, List

from openjarvis.core.registry import TTSRegistry
from openjarvis.speech.tts import TTSBackend, TTSResult

_ENGINE_LOCK = threading.Lock()


def _voice_text(voice: Any) -> str:
    languages = getattr(voice, "languages", []) or []
    decoded = [
        value.decode("utf-8", errors="ignore") if isinstance(value, bytes) else str(value)
        for value in languages
    ]
    return f"{voice.id} {voice.name} {' '.join(decoded)}".casefold()


@TTSRegistry.register("windows_sapi")
class WindowsSapiTTS(TTSBackend):
    """Synthesize locally using the speech voices installed in Windows."""

    backend_id = "windows_sapi"

    def _engine(self):
        import pyttsx3

        return pyttsx3.init("sapi5")

    def synthesize(
        self,
        text: str,
        *,
        voice_id: str = "",
        speed: float = 1.0,
        output_format: str = "wav",
    ) -> TTSResult:
        if os.name != "nt":
            raise RuntimeError("Windows SAPI is available only on Windows.")
        if output_format.lower() not in ("wav", "wave"):
            raise ValueError("Windows SAPI returns WAV audio.")

        with _ENGINE_LOCK, tempfile.TemporaryDirectory(prefix="openjarvis-voice-") as temp_dir:
            wav_path = Path(temp_dir) / "reply.wav"
            engine = self._engine()
            voices = engine.getProperty("voices") or []
            selected = next((voice for voice in voices if voice.id == voice_id), None)
            if selected is None:
                selected = next(
                    (
                        voice
                        for voice in voices
                        if any(
                            marker in _voice_text(voice)
                            for marker in ("pt-br", "pt_br", "0416", "portuguese", "brazil")
                        )
                    ),
                    None,
                )
            if selected is not None:
                engine.setProperty("voice", selected.id)
            engine.setProperty("rate", max(100, min(300, round(175 * speed))))
            engine.setProperty("volume", 1.0)
            engine.save_to_file(text, str(wav_path))
            engine.runAndWait()
            engine.stop()
            audio = wav_path.read_bytes()
            voice_name = selected.id if selected is not None else "windows-default"

        return TTSResult(
            audio=audio,
            format="wav",
            voice_id=voice_name,
            sample_rate=22050,
            metadata={"backend": self.backend_id, "local": True},
        )

    def available_voices(self) -> List[str]:
        if os.name != "nt":
            return []
        with _ENGINE_LOCK:
            return [voice.id for voice in self._engine().getProperty("voices") or []]

    def health(self) -> bool:
        if os.name != "nt":
            return False
        try:
            with _ENGINE_LOCK:
                return bool(self._engine().getProperty("voices"))
        except Exception:
            return False


__all__ = ["WindowsSapiTTS"]
