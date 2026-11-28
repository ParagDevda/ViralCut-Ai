from __future__ import annotations

import json
import re
import shutil
import time
import uuid
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

from .. import database
from ..config import settings
from .captions import make_caption_cues, write_srt
from .metadata import build_metadata
from .reap_client import ReapClient
from .selection import select_candidates
from .transcription import transcribe
from .validators import probe_video
from .video import render_clip


def _slug(value: str) -> str:
    slug = re.sub(r"[^A-Za-z0-9]+", "_", value).strip("_").lower()
    return slug[:64] or "project"


def _write_report(project: dict[str, Any], clips: list[dict[str, Any]], status: str, error: str | None = None) -> Path:
    project_dir = settings.output_dir / _slug(project["name"])
    project_dir.mkdir(parents=True, exist_ok=True)
    report = project_dir / "report.txt"
    processed = datetime.now(UTC).astimezone().isoformat(timespec="seconds")
    rows = [
        f"Project: {project['name']}",
        f"Original video: {project.get('original_name') or project.get('source_url') or 'Unknown'}",
        f"Processed: {processed}",
        f"Status: {status}",
        f"Clips generated: {len(clips)}",
    ]
    for index, clip in enumerate(clips, 1):
        rows.extend([
            "",
            f"Clip {index:02d}: {clip.get('recommended_title', 'Untitled')}",
            f"Start/end: {clip.get('start_seconds', 0):.2f}s - {clip.get('end_seconds', 0):.2f}s",
            f"Duration: {clip.get('duration', 0):.2f}s",
            f"Description: {clip.get('description', '')}",
            f"Status: {'ready' if clip.get('video_path') else 'failed'}",
        ])
    if error:
        rows.extend(["", f"Error: {error}"])
    report.write_text("\n".join(rows) + "\n", encoding="utf-8")
    settings.reports_dir.mkdir(parents=True, exist_ok=True)
    shutil.copy2(report, settings.reports_dir / f"{_slug(project['name'])}_report.txt")
    return report


def _write_metadata(project: dict[str, Any], clips: list[dict[str, Any]]) -> Path:
    path = settings.output_dir / _slug(project["name"]) / "metadata.json"
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps({"project": project["name"], "category": project["category"], "target_platform": project["target_platform"], "clips": clips}, ensure_ascii=False, indent=2), encoding="utf-8")
    return path


def run_pipeline(project_id: str) -> None:
    project = database.get_project(project_id)
    if not project:
        return
    clips: list[dict[str, Any]] = []
    try:
        database.update_project(project_id, status="processing", stage="Video acquisition", progress=5, error=None)
        if project["engine"] == "reap":
            clips = _process_reap(project)
        else:
            clips = _process_local(project)
        metadata_path = _write_metadata(project, clips)
        report_path = _write_report(project, clips, "completed")
        database.update_project(
            project_id, status="completed", stage="Complete", progress=100,
            metadata_path=str(metadata_path), report_path=str(report_path), error=None,
        )
    except Exception as exc:
        message = str(exc)[:1200]
        try:
            report_path = _write_report(project, clips, "failed", message)
            database.update_project(project_id, status="failed", stage="Failed", error=message, report_path=str(report_path))
        except Exception:
            database.update_project(project_id, status="failed", stage="Failed", error=message)


def _process_local(project: dict[str, Any]) -> list[dict[str, Any]]:
    project_id = project["id"]
    source_path = Path(project["source_path"] or "")
    if not source_path.exists():
        raise RuntimeError("The original video file is missing from the Input folder.")
    info = probe_video(source_path)
    database.update_project(project_id, stage="Video analysis", progress=12, duration_seconds=info["duration"])
    if not info["has_audio"]:
        raise RuntimeError("This video has no audio track. Local transcription needs speech audio.")
    project_dir = settings.output_dir / _slug(project["name"])
    project_dir.mkdir(parents=True, exist_ok=True)
    transcript_path = project_dir / "transcript.json"
    database.update_project(project_id, stage="Speech transcription", progress=20)
    transcript = transcribe(source_path, transcript_path, project["subtitle_language"])
    database.update_project(project_id, stage="Moment selection", progress=42, transcript_path=str(transcript_path))
    candidates = select_candidates(
        transcript["words"], project["category"], int(project["clip_count"]),
        int(project["min_duration"]), int(project["max_duration"]),
    )
    if not candidates:
        raise RuntimeError(
            "No complete transcript segments fit the selected duration range. Try a shorter minimum duration or another video."
        )
    brand = database.get_setting("branding", {}) or {}
    completed: list[dict[str, Any]] = []
    for index, candidate in enumerate(candidates, 1):
        database.update_project(project_id, stage=f"Rendering clip {index} of {len(candidates)}", progress=50 + round((index - 1) / len(candidates) * 40))
        stem = f"Clip_{index:02d}"
        caption_path = project_dir / f"captions_{index:02d}.srt"
        cues = make_caption_cues(transcript["words"], candidate["start"], candidate["end"])
        write_srt(cues, caption_path)
        video_path = project_dir / f"{stem}.mp4"
        render_clip(
            source_path, video_path, caption_path, candidate["start"], candidate["end"],
            project["caption_style"], brand,
        )
        meta = build_metadata(candidate, project["category"], project["target_platform"])
        clip = database.create_clip({
            "id": str(uuid.uuid4()), "project_id": project_id,
            "start_seconds": candidate["start"], "end_seconds": candidate["end"],
            "duration": candidate["duration"], "summary": candidate["text"][:500],
            "engagement_score": candidate["score"], "score_type": "local editorial heuristic",
            "score_breakdown": candidate["score_breakdown"],
            "hook": meta["hook"], "title_options": meta["title_options"],
            "recommended_title": meta["recommended_title"], "description": meta["description"],
            "hashtags": meta["hashtags"], "category": project["category"],
            "target_platform": project["target_platform"], "video_path": str(video_path),
            "caption_path": str(caption_path), "approved": None,
            "created_at": database.now_iso(),
        })
        completed.append(clip)
    return completed


def _process_reap(project: dict[str, Any]) -> list[dict[str, Any]]:
    client = ReapClient()
    try:
        if project.get("source_url"):
            external_id = client.create_from_url(
                project["source_url"], count=int(project["clip_count"]),
                min_duration=int(project["min_duration"]), max_duration=int(project["max_duration"]),
                category=project["category"],
            )
        else:
            external_id = client.create_from_file(
                project["source_path"], count=int(project["clip_count"]),
                min_duration=int(project["min_duration"]), max_duration=int(project["max_duration"]),
                category=project["category"],
            )
        database.update_project(project["id"], stage="Reap processing", progress=None, external_project_id=external_id)

        def update_status(status: str) -> None:
            database.update_project(project["id"], stage=f"Reap: {status}", progress=None)

        client.wait_for_project(external_id, update_status)
        reap_clips = client.get_clips(external_id)
        project_dir = settings.output_dir / _slug(project["name"])
        completed: list[dict[str, Any]] = []
        for index, reap_clip in enumerate(reap_clips[: int(project["clip_count"])], 1):
            clip_url = reap_clip.get("clipUrl") or reap_clip.get("url")
            if not clip_url:
                continue
            video_path = client.download_clip(str(clip_url), project_dir / f"Clip_{index:02d}.mp4")
            media = probe_video(video_path)
            start = reap_clip.get("startTime")
            end = reap_clip.get("endTime")
            if start is None:
                segments = reap_clip.get("segments") or []
                if segments:
                    start = segments[0][0]
                    end = segments[-1][1]
            start = float(start or 0)
            end = float(end if end is not None else start + float(reap_clip.get("duration") or media["duration"]))
            duration = max(0.01, float(reap_clip.get("duration") or media["duration"]))
            title = (reap_clip.get("title") or f"Clip {index}").strip()
            description = str(reap_clip.get("caption") or reap_clip.get("description") or "")
            hashtags = reap_clip.get("hashtags") or []
            if isinstance(hashtags, str):
                hashtags = re.findall(r"#[\w]+", hashtags)
            titles = [title, f"A moment about {reap_clip.get('topic') or project['category']}", f"{project['category']}: a short clip"]
            captions_path = None
            clip = database.create_clip({
                "id": str(uuid.uuid4()), "project_id": project["id"],
                "start_seconds": start, "end_seconds": end, "duration": duration,
                "summary": str(reap_clip.get("topic") or description or title)[:500],
                "engagement_score": float(reap_clip.get("viralityScore") or 0),
                "score_type": "Reap estimate",
                "score_breakdown": {}, "hook": str(reap_clip.get("hook") or title),
                "title_options": titles, "recommended_title": title,
                "description": description or f"A clip about {project['category'].lower()}.",
                "hashtags": hashtags, "category": project["category"],
                "target_platform": project["target_platform"], "video_path": str(video_path),
                "caption_path": captions_path, "approved": None,
                "created_at": database.now_iso(),
            })
            completed.append(clip)
        if not completed:
            raise RuntimeError("Reap returned no downloadable clips.")
        return completed
    finally:
        client.close()
