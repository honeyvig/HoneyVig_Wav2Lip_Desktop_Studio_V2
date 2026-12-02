from __future__ import annotations
import os
from pathlib import Path


def _init_com():
    if os.name == "nt":
        try:
            import pythoncom
            pythoncom.CoInitialize()
        except Exception:
            pass


def list_voices() -> list[dict]:
    _init_com()
    import pyttsx3
    engine = pyttsx3.init("sapi5" if os.name == "nt" else None)
    voices = []
    for i, voice in enumerate(engine.getProperty("voices") or []):
        voices.append({"index": i, "id": voice.id, "name": voice.name})
    engine.stop()
    return voices


def synthesize(text: str, output_path: str, voice_id: str = "", rate: int = 165, volume: float = 1.0) -> str:
    if not text or not text.strip():
        raise ValueError("Enter or load text before generating speech.")
    _init_com()
    import pyttsx3
    engine = pyttsx3.init("sapi5" if os.name == "nt" else None)
    if voice_id:
        engine.setProperty("voice", voice_id)
    engine.setProperty("rate", int(rate))
    engine.setProperty("volume", max(0.0, min(float(volume), 1.0)))
    path = Path(output_path).resolve()
    path.parent.mkdir(parents=True, exist_ok=True)
    engine.save_to_file(text, str(path))
    engine.runAndWait()
    engine.stop()
    if not path.exists() or path.stat().st_size < 1000:
        raise RuntimeError("Windows text-to-speech did not create a WAV. Install a Windows speech voice or choose an existing narration audio file.")
    return str(path)
