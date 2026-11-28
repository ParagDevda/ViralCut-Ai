from __future__ import annotations

import json
from pathlib import Path
from typing import Any


class TranscriptionUnavailable(RuntimeError):
    pass


def transcribe(video_path: str | Path, output_path: str | Path, language: str = "auto") -> dict[str, Any]:
    try:
        from faster_whisper import WhisperModel
    except ImportError as exc:
        raise TranscriptionUnavailable(
            "Local transcription is not installed. Install backend/requirements-ai.txt, then retry."
        ) from exc

    from ..config import settings

    requested_language = {"en": "en", "hi": "hi", "auto": None}.get(language, None)
    try:
        model = WhisperModel(settings.whisper_model, device="cpu", compute_type="int8")
        segments_iter, info = model.transcribe(
            str(video_path), language=requested_language, word_timestamps=True, vad_filter=True,
            beam_size=3,
        )
        words: list[dict[str, Any]] = []
        for segment in segments_iter:
            if segment.words:
                for word in segment.words:
                    if word.start is not None and word.end is not None:
                        words.append({
                            "start": float(word.start), "end": float(word.end),
                            "word": word.word, "probability": float(word.probability or 0),
                        })
            elif segment.text.strip():
                words.append({"start": float(segment.start), "end": float(segment.end), "word": segment.text.strip(), "probability": 0.5})
    except Exception as exc:
        raise TranscriptionUnavailable(f"Local transcription failed: {exc}") from exc

    if not words:
        raise TranscriptionUnavailable("No speech was detected. The video may be silent or the audio may be unclear.")
    result = {
        "language": info.language,
        "language_probability": float(info.language_probability or 0),
        "text": "".join(w["word"] if w["word"].startswith((" ", ".", ",", "!", "?", ":", ";")) else " " + w["word"] for w in words).strip(),
        "words": words,
    }
    path = Path(output_path)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(result, ensure_ascii=False, indent=2), encoding="utf-8")
    return result
