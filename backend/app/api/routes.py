from __future__ import annotations

import importlib.util
import shutil
import uuid
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

from fastapi import APIRouter, BackgroundTasks, File, Form, HTTPException, UploadFile
from fastapi.concurrency import run_in_threadpool
from fastapi.responses import FileResponse
from fastapi.encoders import jsonable_encoder
from pydantic import ValidationError

from .. import database
from ..config import settings
from ..schemas import Branding, ProjectOptions, ReviewUpdate
from ..services.pipeline import run_pipeline
from ..services.validators import ALLOWED_VIDEO_EXTENSIONS, MediaValidationError, is_youtube_url, probe_video, safe_filename

router = APIRouter(prefix="/api")


def _public_clip(clip: dict[str, Any]) -> dict[str, Any]:
    result = {key: value for key, value in clip.items() if key not in {"video_path", "caption_path"}}
    result["video_url"] = f"/api/clips/{clip['id']}/stream" if clip.get("video_path") else None
    result["download_url"] = f"/api/clips/{clip['id']}/download" if clip.get("video_path") else None
    result["caption_url"] = f"/api/clips/{clip['id']}/captions" if clip.get("caption_path") else None
    return result


def _public_project(project: dict[str, Any], include_clips: bool = False) -> dict[str, Any]:
    result = {key: value for key, value in project.items() if key not in {"source_path", "transcript_path", "metadata_path", "report_path"}}
    result["report_url"] = f"/api/projects/{project['id']}/report" if project.get("report_path") else None
    if include_clips:
        result["clips"] = [_public_clip(clip) for clip in project.get("clips", [])]
    return result


def _validate_project_options(raw: dict[str, Any]) -> ProjectOptions:
    try:
        return ProjectOptions.model_validate(raw)
    except ValidationError as exc:
        raise HTTPException(status_code=422, detail=jsonable_encoder(exc.errors(include_input=False))) from exc


def _resolve_project_file(value: str | None, output_root: Path | None = None) -> Path:
    if not value:
        raise HTTPException(status_code=404, detail="The requested file is not available.")
    path = Path(value).resolve()
    allowed_roots = [settings.output_dir.resolve(), settings.reports_dir.resolve()]
    if output_root:
        allowed_roots.append(output_root.resolve())
    if not any(path == root or root in path.parents for root in allowed_roots):
        raise HTTPException(status_code=403, detail="The requested file is outside the export folder.")
    if not path.exists() or not path.is_file():
        raise HTTPException(status_code=404, detail="The requested export file has not been created yet.")
    return path


@router.get("/health")
def health() -> dict[str, str]:
    return {"status": "ok", "service": "ViralCut AI API"}


@router.get("/capabilities")
def capabilities() -> dict[str, Any]:
    return {
        "ffmpeg_available": shutil.which("ffmpeg") is not None,
        "ffprobe_available": shutil.which("ffprobe") is not None,
        "local_transcription_available": importlib.util.find_spec("faster_whisper") is not None,
        "local_transcription_model": settings.whisper_model,
        "reap_api_configured": bool(settings.reap_api_key),
        "reap_mcp_endpoint": "https://mcp.reap.video/mcp",
        "supported_upload_formats": sorted(ALLOWED_VIDEO_EXTENSIONS),
        "local_mode": "uploads only; no third-party processing or download fees",
        "reap_mode": "Requires REAP_API_KEY and explicit per-project authorization. Reap account plan or credits may be required.",
    }


@router.get("/dashboard")
def dashboard() -> dict[str, Any]:
    return database.dashboard_stats()


@router.get("/projects")
def projects() -> list[dict[str, Any]]:
    return [_public_project(project) for project in database.list_projects()]


@router.get("/projects/{project_id}")
def project_detail(project_id: str) -> dict[str, Any]:
    project = database.get_project(project_id, include_clips=True)
    if not project:
        raise HTTPException(status_code=404, detail="Project not found.")
    return _public_project(project, include_clips=True)


@router.post("/projects", status_code=201)
async def create_project(
    name: str = Form(...),
    category: str = Form(...),
    target_platform: str = Form("YouTube Shorts"),
    clip_count: int = Form(5),
    min_duration: int = Form(30),
    max_duration: int = Form(60),
    subtitle_language: str = Form("auto"),
    caption_style: str = Form("bold"),
    engine: str = Form("local"),
    authorize_external_processing: bool = Form(False),
    source_url: str = Form(""),
    file: UploadFile | None = File(None),
) -> dict[str, Any]:
    options = _validate_project_options({
        "name": name.strip(), "category": category, "target_platform": target_platform,
        "clip_count": clip_count, "min_duration": min_duration, "max_duration": max_duration,
        "subtitle_language": subtitle_language, "caption_style": caption_style,
        "engine": engine, "authorize_external_processing": authorize_external_processing,
    })
    normalized_url = source_url.strip()
    if file and normalized_url:
        raise HTTPException(status_code=422, detail="Provide a video URL or upload a file, not both.")
    if not file and not normalized_url:
        raise HTTPException(status_code=422, detail="Provide a YouTube URL or choose a local video file.")
    if normalized_url and not is_youtube_url(normalized_url):
        raise HTTPException(status_code=422, detail="Enter a valid YouTube video, Shorts, or live URL.")
    if normalized_url and options.engine != "reap":
        raise HTTPException(status_code=422, detail="YouTube URLs require Reap processing. Local mode accepts uploaded files only.")
    if options.engine == "reap":
        if not settings.reap_api_key:
            raise HTTPException(status_code=503, detail="Reap API is not configured. Add REAP_API_KEY to your local .env file; Codex MCP OAuth is separate from backend API access.")
        if not options.authorize_external_processing:
            raise HTTPException(status_code=400, detail="Confirm that Reap may receive this video and use plan or media credits.")

    project_id = str(uuid.uuid4())
    source_path: Path | None = None
    original_name: str | None = None
    source_type = "youtube" if normalized_url else "upload"
    duration_seconds = None
    if file:
        original_name = safe_filename(file.filename or "video.mp4")
        extension = Path(original_name).suffix.lower()
        if extension not in ALLOWED_VIDEO_EXTENSIONS:
            raise HTTPException(status_code=415, detail="Unsupported video format. Upload MP4, MOV, MKV, WebM, AVI, M4V, or MPEG.")
        source_path = settings.input_dir / f"{project_id}_{original_name}"
        size = 0
        try:
            settings.ensure_directories()
            with source_path.open("wb") as output:
                while chunk := await file.read(1024 * 1024):
                    size += len(chunk)
                    if size > settings.max_upload_bytes:
                        raise HTTPException(status_code=413, detail="The uploaded video exceeds the configured 5 GB limit.")
                    output.write(chunk)
        except HTTPException:
            source_path.unlink(missing_ok=True)
            raise
        except OSError as exc:
            source_path.unlink(missing_ok=True)
            raise HTTPException(status_code=500, detail="The uploaded video could not be saved to the Input folder.") from exc
        finally:
            await file.close()
        if options.engine == "reap" and extension not in {".mp4", ".mov"}:
            source_path.unlink(missing_ok=True)
            raise HTTPException(status_code=415, detail="Reap accepts MP4 and MOV uploads. Choose local processing for other FFmpeg formats.")
        try:
            media_info = await run_in_threadpool(probe_video, source_path)
            duration_seconds = media_info["duration"]
        except MediaValidationError as exc:
            source_path.unlink(missing_ok=True)
            raise HTTPException(status_code=415, detail=str(exc)) from exc

    now = database.now_iso()
    record = database.create_project({
        "id": project_id, "name": options.name, "source_type": source_type,
        "source_url": normalized_url or None, "source_path": str(source_path) if source_path else None,
        "original_name": original_name, "category": options.category,
        "target_platform": options.target_platform, "clip_count": options.clip_count,
        "min_duration": options.min_duration, "max_duration": options.max_duration,
        "subtitle_language": options.subtitle_language, "caption_style": options.caption_style,
        "engine": options.engine, "status": "ready", "stage": "Ready to process",
        "progress": 0, "error": None, "duration_seconds": duration_seconds,
        "transcript_path": None, "metadata_path": None, "report_path": None,
        "external_project_id": None, "created_at": now, "updated_at": now,
    })
    return _public_project(record)


@router.post("/projects/{project_id}/process", status_code=202)
def process_project(project_id: str, background_tasks: BackgroundTasks) -> dict[str, Any]:
    project = database.get_project(project_id)
    if not project:
        raise HTTPException(status_code=404, detail="Project not found.")
    if project["status"] in {"queued", "processing"}:
        return _public_project(project)
    if project["status"] == "completed":
        raise HTTPException(status_code=409, detail="This project is already complete. Use Regenerate to create a new run.")
    if project["engine"] == "local" and not importlib.util.find_spec("faster_whisper"):
        raise HTTPException(status_code=503, detail="Local transcription is not installed. Install backend/requirements-ai.txt, then retry.")
    updated = database.update_project(project_id, status="queued", stage="Queued", progress=0, error=None)
    background_tasks.add_task(run_pipeline, project_id)
    return _public_project(updated or project)


@router.post("/projects/{project_id}/regenerate", status_code=202)
def regenerate_project(
    project_id: str,
    background_tasks: BackgroundTasks,
    request: dict[str, Any],
) -> dict[str, Any]:
    source = database.get_project(project_id)
    if not source:
        raise HTTPException(status_code=404, detail="Project not found.")
    if source["engine"] == "reap" and not request.get("authorize_external_processing"):
        raise HTTPException(status_code=400, detail="Confirm that this rerun may consume Reap plan or media credits.")
    if source["engine"] == "reap" and not settings.reap_api_key:
        raise HTTPException(status_code=503, detail="Reap API is not configured. Set REAP_API_KEY in .env.")
    name = f"{source['name']} rerun {datetime.now(UTC).strftime('%Y%m%d-%H%M%S')}"
    clone = dict(source)
    clone.update({
        "id": str(uuid.uuid4()), "name": name, "status": "queued", "stage": "Queued",
        "progress": 0, "error": None, "transcript_path": None, "metadata_path": None,
        "report_path": None, "external_project_id": None,
        "created_at": database.now_iso(), "updated_at": database.now_iso(),
    })
    created = database.create_project(clone)
    background_tasks.add_task(run_pipeline, created["id"])
    return _public_project(created)


@router.patch("/clips/{clip_id}/review")
def review_clip(clip_id: str, update: ReviewUpdate) -> dict[str, Any]:
    clip = database.update_clip_review(clip_id, update.approved)
    if not clip:
        raise HTTPException(status_code=404, detail="Clip not found.")
    return _public_clip(clip)


@router.get("/clips/{clip_id}/stream")
def stream_clip(clip_id: str) -> FileResponse:
    clip = database.get_clip(clip_id)
    if not clip:
        raise HTTPException(status_code=404, detail="Clip not found.")
    path = _resolve_project_file(clip.get("video_path"))
    return FileResponse(path, media_type="video/mp4", filename=path.name, content_disposition_type="inline")


@router.get("/clips/{clip_id}/download")
def download_clip(clip_id: str) -> FileResponse:
    clip = database.get_clip(clip_id)
    if not clip:
        raise HTTPException(status_code=404, detail="Clip not found.")
    path = _resolve_project_file(clip.get("video_path"))
    return FileResponse(path, media_type="video/mp4", filename=path.name)


@router.get("/clips/{clip_id}/captions")
def download_captions(clip_id: str) -> FileResponse:
    clip = database.get_clip(clip_id)
    if not clip:
        raise HTTPException(status_code=404, detail="Clip not found.")
    path = _resolve_project_file(clip.get("caption_path"))
    return FileResponse(path, media_type="application/x-subrip", filename=path.name)


@router.get("/projects/{project_id}/report")
def download_report(project_id: str) -> FileResponse:
    project = database.get_project(project_id)
    if not project:
        raise HTTPException(status_code=404, detail="Project not found.")
    path = _resolve_project_file(project.get("report_path"))
    return FileResponse(path, media_type="text/plain", filename=path.name)


@router.get("/settings/branding")
def get_branding() -> dict[str, Any]:
    return database.get_setting("branding", Branding().model_dump())


@router.put("/settings/branding")
def update_branding(branding: Branding) -> dict[str, Any]:
    value = branding.model_dump()
    return database.put_setting("branding", value)
