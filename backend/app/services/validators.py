from __future__ import annotations

import json
import re
import subprocess
from pathlib import Path
from urllib.parse import urlparse

ALLOWED_VIDEO_EXTENSIONS = {".mp4", ".mov", ".mkv", ".webm", ".avi", ".m4v", ".mpeg", ".mpg"}
YOUTUBE_HOSTS = {"youtube.com", "www.youtube.com", "m.youtube.com", "youtu.be", "www.youtu.be"}


class MediaValidationError(ValueError):
    pass


def safe_filename(filename: str) -> str:
    name = Path(filename.replace("\\", "/")).name
    name = re.sub(r"[^\w. -]", "_", name, flags=re.UNICODE).strip(" .")
    return name[:180] or "video.mp4"


def is_youtube_url(url: str) -> bool:
    try:
        parsed = urlparse(url.strip())
        if parsed.scheme not in {"http", "https"} or (parsed.hostname or "").lower() not in YOUTUBE_HOSTS:
            return False
        if parsed.hostname and parsed.hostname.lower().endswith("youtu.be"):
            return bool(parsed.path.strip("/"))
        return parsed.path == "/watch" and bool(dict(pair.split("=", 1) for pair in parsed.query.split("&") if "=" in pair).get("v")) or parsed.path.startswith(("/shorts/", "/live/", "/embed/"))
    except (ValueError, AttributeError):
        return False


def probe_video(path: str | Path) -> dict:
    file_path = Path(path)
    if not file_path.exists() or not file_path.is_file():
        raise MediaValidationError("The uploaded video file is missing.")
    if file_path.suffix.lower() not in ALLOWED_VIDEO_EXTENSIONS:
        raise MediaValidationError("Unsupported video format. Upload MP4, MOV, MKV, WebM, AVI, or M4V.")
    try:
        result = subprocess.run(
            ["ffprobe", "-v", "error", "-show_streams", "-show_format", "-of", "json", str(file_path)],
            capture_output=True,
            text=True,
            timeout=45,
            check=True,
        )
        media = json.loads(result.stdout)
    except FileNotFoundError as exc:
        raise MediaValidationError("FFprobe is not installed or is not available on PATH.") from exc
    except (subprocess.CalledProcessError, subprocess.TimeoutExpired, json.JSONDecodeError) as exc:
        raise MediaValidationError("FFprobe could not read this video. Check that the file is a valid media file.") from exc
    streams = media.get("streams", [])
    video = next((s for s in streams if s.get("codec_type") == "video"), None)
    if not video:
        raise MediaValidationError("The file does not contain a video stream.")
    duration = float(media.get("format", {}).get("duration") or video.get("duration") or 0)
    if duration <= 0:
        raise MediaValidationError("The video duration could not be read.")
    return {
        "duration": duration,
        "width": int(video.get("width") or 0),
        "height": int(video.get("height") or 0),
        "has_audio": any(s.get("codec_type") == "audio" for s in streams),
        "format": media.get("format", {}).get("format_name", "unknown"),
    }
