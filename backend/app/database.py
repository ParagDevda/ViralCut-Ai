from __future__ import annotations

import json
import sqlite3
from contextlib import contextmanager
from datetime import UTC, datetime
from typing import Any, Iterator

from .config import settings


def now_iso() -> str:
    return datetime.now(UTC).isoformat()


@contextmanager
def connect() -> Iterator[sqlite3.Connection]:
    settings.ensure_directories()
    connection = sqlite3.connect(settings.database_path, timeout=30)
    connection.row_factory = sqlite3.Row
    connection.execute("PRAGMA foreign_keys = ON")
    connection.execute("PRAGMA journal_mode = WAL")
    try:
        yield connection
        connection.commit()
    except Exception:
        connection.rollback()
        raise
    finally:
        connection.close()


def init_db() -> None:
    with connect() as db:
        db.executescript(
            """
            CREATE TABLE IF NOT EXISTS projects (
                id TEXT PRIMARY KEY,
                name TEXT NOT NULL,
                source_type TEXT NOT NULL,
                source_url TEXT,
                source_path TEXT,
                original_name TEXT,
                category TEXT NOT NULL,
                target_platform TEXT NOT NULL,
                clip_count INTEGER NOT NULL,
                min_duration INTEGER NOT NULL,
                max_duration INTEGER NOT NULL,
                subtitle_language TEXT NOT NULL,
                caption_style TEXT NOT NULL,
                engine TEXT NOT NULL,
                status TEXT NOT NULL,
                stage TEXT NOT NULL,
                progress INTEGER DEFAULT 0,
                error TEXT,
                duration_seconds REAL,
                transcript_path TEXT,
                metadata_path TEXT,
                report_path TEXT,
                external_project_id TEXT,
                created_at TEXT NOT NULL,
                updated_at TEXT NOT NULL
            );
            CREATE TABLE IF NOT EXISTS clips (
                id TEXT PRIMARY KEY,
                project_id TEXT NOT NULL REFERENCES projects(id) ON DELETE CASCADE,
                start_seconds REAL NOT NULL,
                end_seconds REAL NOT NULL,
                duration REAL NOT NULL,
                summary TEXT NOT NULL,
                engagement_score REAL NOT NULL,
                score_type TEXT NOT NULL DEFAULT 'local editorial heuristic',
                score_breakdown TEXT NOT NULL,
                hook TEXT NOT NULL,
                title_options TEXT NOT NULL,
                recommended_title TEXT NOT NULL,
                description TEXT NOT NULL,
                hashtags TEXT NOT NULL,
                category TEXT NOT NULL,
                target_platform TEXT NOT NULL,
                video_path TEXT,
                caption_path TEXT,
                approved INTEGER,
                created_at TEXT NOT NULL
            );
            CREATE INDEX IF NOT EXISTS clips_project_id_idx ON clips(project_id);
            CREATE TABLE IF NOT EXISTS settings (
                key TEXT PRIMARY KEY,
                value TEXT NOT NULL,
                updated_at TEXT NOT NULL
            );
            """
        )
        clip_columns = {row[1] for row in db.execute("PRAGMA table_info(clips)").fetchall()}
        if "score_type" not in clip_columns:
            db.execute("ALTER TABLE clips ADD COLUMN score_type TEXT NOT NULL DEFAULT 'local editorial heuristic'")


def _decode_json_fields(row: dict[str, Any]) -> dict[str, Any]:
    for field in ("score_breakdown", "title_options", "hashtags"):
        if field in row and isinstance(row[field], str):
            try:
                row[field] = json.loads(row[field])
            except json.JSONDecodeError:
                row[field] = [] if field != "score_breakdown" else {}
    if "approved" in row and row["approved"] is not None:
        row["approved"] = bool(row["approved"])
    return row


def project_dict(row: sqlite3.Row | None, include_clips: bool = False) -> dict[str, Any] | None:
    if row is None:
        return None
    result = dict(row)
    if include_clips:
        result["clips"] = list_clips(result["id"])
    return result


def clip_dict(row: sqlite3.Row | None) -> dict[str, Any] | None:
    return _decode_json_fields(dict(row)) if row else None


def create_project(project: dict[str, Any]) -> dict[str, Any]:
    with connect() as db:
        fields = list(project)
        db.execute(
            f"INSERT INTO projects ({','.join(fields)}) VALUES ({','.join('?' for _ in fields)})",
            [project[field] for field in fields],
        )
        row = db.execute("SELECT * FROM projects WHERE id = ?", (project["id"],)).fetchone()
    return dict(row)


def get_project(project_id: str, include_clips: bool = False) -> dict[str, Any] | None:
    with connect() as db:
        row = db.execute("SELECT * FROM projects WHERE id = ?", (project_id,)).fetchone()
    return project_dict(row, include_clips)


def list_projects(limit: int = 100) -> list[dict[str, Any]]:
    with connect() as db:
        rows = db.execute(
            "SELECT p.*, (SELECT COUNT(*) FROM clips c WHERE c.project_id=p.id) AS clips_generated "
            "FROM projects p ORDER BY p.created_at DESC LIMIT ?", (limit,)
        ).fetchall()
    return [dict(row) for row in rows]


def update_project(project_id: str, **values: Any) -> dict[str, Any] | None:
    if not values:
        return get_project(project_id)
    values["updated_at"] = now_iso()
    assignments = ",".join(f"{key} = ?" for key in values)
    with connect() as db:
        db.execute(f"UPDATE projects SET {assignments} WHERE id = ?", [*values.values(), project_id])
        row = db.execute("SELECT * FROM projects WHERE id = ?", (project_id,)).fetchone()
    return project_dict(row)


def create_clip(clip: dict[str, Any]) -> dict[str, Any]:
    encoded = dict(clip)
    for field in ("score_breakdown", "title_options", "hashtags"):
        encoded[field] = json.dumps(encoded[field], ensure_ascii=False)
    with connect() as db:
        fields = list(encoded)
        db.execute(
            f"INSERT INTO clips ({','.join(fields)}) VALUES ({','.join('?' for _ in fields)})",
            [encoded[field] for field in fields],
        )
        row = db.execute("SELECT * FROM clips WHERE id = ?", (clip["id"],)).fetchone()
    return clip_dict(row) or {}


def list_clips(project_id: str) -> list[dict[str, Any]]:
    with connect() as db:
        rows = db.execute(
            "SELECT * FROM clips WHERE project_id = ? ORDER BY start_seconds ASC", (project_id,)
        ).fetchall()
    return [clip_dict(row) or {} for row in rows]


def get_clip(clip_id: str) -> dict[str, Any] | None:
    with connect() as db:
        row = db.execute("SELECT * FROM clips WHERE id = ?", (clip_id,)).fetchone()
    return clip_dict(row)


def update_clip_review(clip_id: str, approved: bool) -> dict[str, Any] | None:
    with connect() as db:
        db.execute("UPDATE clips SET approved = ? WHERE id = ?", (int(approved), clip_id))
        row = db.execute("SELECT * FROM clips WHERE id = ?", (clip_id,)).fetchone()
    return clip_dict(row)


def get_setting(key: str, default: Any = None) -> Any:
    with connect() as db:
        row = db.execute("SELECT value FROM settings WHERE key = ?", (key,)).fetchone()
    return json.loads(row["value"]) if row else default


def put_setting(key: str, value: Any) -> Any:
    with connect() as db:
        db.execute(
            "INSERT INTO settings(key,value,updated_at) VALUES(?,?,?) "
            "ON CONFLICT(key) DO UPDATE SET value=excluded.value,updated_at=excluded.updated_at",
            (key, json.dumps(value, ensure_ascii=False), now_iso()),
        )
    return value


def dashboard_stats() -> dict[str, Any]:
    with connect() as db:
        total_projects = db.execute("SELECT COUNT(*) FROM projects").fetchone()[0]
        processed = db.execute("SELECT COUNT(*) FROM projects WHERE status = 'completed'").fetchone()[0]
        total_clips = db.execute("SELECT COUNT(*) FROM clips").fetchone()[0]
        recent = db.execute("SELECT * FROM projects ORDER BY created_at DESC LIMIT 6").fetchall()
    return {
        "total_projects": total_projects,
        "videos_processed": processed,
        "clips_generated": total_clips,
        "recent_projects": [dict(row) for row in recent],
    }
