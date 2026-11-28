from __future__ import annotations

import subprocess
from pathlib import Path
from typing import Any

from .captions import make_caption_cues, write_srt
from .validators import probe_video


def _face_crop_x(video_path: Path, crop_width: int, frame_width: int, start: float, duration: float) -> tuple[int, bool]:
    try:
        import cv2
    except ImportError:
        return max(0, (frame_width - crop_width) // 2), False
    try:
        detector = cv2.CascadeClassifier(str(Path(cv2.data.haarcascades) / "haarcascade_frontalface_default.xml"))
        cap = cv2.VideoCapture(str(video_path))
        centers: list[float] = []
        for offset in (0.15, 0.35, 0.55, 0.75, 0.9):
            cap.set(cv2.CAP_PROP_POS_MSEC, (start + duration * offset) * 1000)
            ok, frame = cap.read()
            if not ok:
                continue
            gray = cv2.cvtColor(frame, cv2.COLOR_BGR2GRAY)
            faces = detector.detectMultiScale(gray, scaleFactor=1.12, minNeighbors=4, minSize=(40, 40))
            if len(faces):
                x, _, width, _ = max(faces, key=lambda face: face[2] * face[3])
                centers.append(float(x + width / 2))
        cap.release()
        center = sum(centers) / len(centers) if centers else frame_width / 2
        return max(0, min(frame_width - crop_width, round(center - crop_width / 2))), bool(centers)
    except Exception:
        return max(0, (frame_width - crop_width) // 2), False


def _ffmpeg_subtitles_path(path: Path) -> str:
    value = path.resolve().as_posix()
    value = value.replace(":", r"\:").replace("'", r"\'").replace(",", r"\,").replace("[", r"\[").replace("]", r"\]")
    return value


def render_clip(
    video_path: str | Path,
    output_path: str | Path,
    caption_path: str | Path,
    start: float,
    end: float,
    style: str = "bold",
    brand: dict[str, Any] | None = None,
    progress_callback: Any = None,
) -> dict[str, Any]:
    source, output, captions = Path(video_path), Path(output_path), Path(caption_path)
    output.parent.mkdir(parents=True, exist_ok=True)
    info = probe_video(source)
    crop_width = max(2, min(info["width"], round(info["height"] * 9 / 16)))
    crop_x, face_found = _face_crop_x(source, crop_width, info["width"], start, end - start)
    caption_style = {
        "bold": "FontSize=52,PrimaryColour=&H00FFFFFF,OutlineColour=&H00101010,BorderStyle=1,Outline=4,Shadow=1,Bold=1,Alignment=2,MarginV=180",
        "clean": "FontSize=48,PrimaryColour=&H00FFFFFF,OutlineColour=&H00101010,BorderStyle=1,Outline=3,Shadow=0,Bold=0,Alignment=2,MarginV=180",
        "highlight": "FontSize=52,PrimaryColour=&H004DD8FF,OutlineColour=&H00000000,BorderStyle=3,BackColour=&H99000000,Outline=1,Shadow=0,Bold=1,Alignment=2,MarginV=180",
    }.get(style, "FontSize=52,PrimaryColour=&H00FFFFFF,OutlineColour=&H00101010,BorderStyle=1,Outline=4,Shadow=1,Bold=1,Alignment=2,MarginV=180")
    brand = brand or {}
    color = str(brand.get("highlight_color" if style == "highlight" else "caption_color", "#FFFFFF")).lstrip("#")
    if len(color) == 6:
        r, g, b = color[0:2], color[2:4], color[4:6]
        ass_color = f"&H00{b}{g}{r}"
        caption_style = caption_style.replace("&H00FFFFFF", ass_color)
    font = str(brand.get("caption_font", "Arial")).replace("'", "")
    caption_style = caption_style.replace("FontSize=", f"FontName={font},FontSize=", 1)
    subtitle_filter = f"subtitles='{_ffmpeg_subtitles_path(captions)}':force_style='{caption_style}'"
    video_filter = f"crop={crop_width}:{info['height']}:{crop_x}:0,scale=1080:1920,fps=30,setsar=1,{subtitle_filter}"
    brand_name = str(brand.get("brand_name", "")).strip()
    if brand_name:
        escaped = brand_name.replace("\\", r"\\").replace(":", r"\:").replace("'", r"\'").replace("%", r"\%")
        video_filter += f",drawtext=text='{escaped}':font='{font}':fontcolor=white@0.88:fontsize=26:borderw=2:bordercolor=black@0.45:x=w-tw-42:y=h-th-56"
    command = [
        "ffmpeg", "-hide_banner", "-loglevel", "error", "-y", "-ss", f"{start:.3f}", "-i", str(source),
        "-t", f"{end - start:.3f}", "-map", "0:v:0", "-map", "0:a:0?", "-vf", video_filter,
        "-c:v", "libx264", "-preset", "veryfast", "-crf", "20", "-c:a", "aac", "-b:a", "192k",
        "-movflags", "+faststart", str(output),
    ]
    try:
        subprocess.run(command, capture_output=True, text=True, timeout=max(300, int((end - start) * 20)), check=True)
    except FileNotFoundError as exc:
        raise RuntimeError("FFmpeg is not installed or is not available on PATH.") from exc
    except subprocess.TimeoutExpired as exc:
        raise RuntimeError("FFmpeg timed out while rendering this clip.") from exc
    except subprocess.CalledProcessError as exc:
        raise RuntimeError(f"FFmpeg failed to render this clip: {exc.stderr[-1000:]}") from exc
    if not output.exists() or output.stat().st_size == 0:
        raise RuntimeError("FFmpeg reported success but did not create a clip file.")
    rendered = probe_video(output)
    if rendered["width"] != 1080 or rendered["height"] != 1920:
        raise RuntimeError(f"Rendered clip has unexpected dimensions {rendered['width']}x{rendered['height']}.")
    if rendered["duration"] < 1:
        raise RuntimeError("Rendered clip failed duration validation.")
    return {"path": str(output), "duration": rendered["duration"], "width": rendered["width"], "height": rendered["height"], "framing": "face-aware crop" if face_found else "center crop"}
