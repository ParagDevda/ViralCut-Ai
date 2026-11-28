from __future__ import annotations

from pathlib import Path

from fastapi.testclient import TestClient

from app.main import app


def test_health_and_capabilities(isolated_settings: Path):
    with TestClient(app) as client:
        assert client.get("/api/health").json()["status"] == "ok"
        capabilities = client.get("/api/capabilities").json()
        assert "reap_api_configured" in capabilities
        assert "ffmpeg_available" in capabilities


def test_create_local_video_project(isolated_settings: Path, sample_video: Path):
    with TestClient(app) as client:
        response = client.post(
            "/api/projects",
            data={
                "name": "Test interview", "category": "Podcasts and interviews",
                "target_platform": "YouTube Shorts", "clip_count": "4",
                "min_duration": "20", "max_duration": "40", "engine": "local",
            },
            files={"file": ("test.mp4", sample_video.read_bytes(), "video/mp4")},
        )
        assert response.status_code == 201, response.text
        project = response.json()
        assert project["status"] == "ready"
        assert project["source_type"] == "upload"
        assert "source_path" not in project
        detail = client.get(f"/api/projects/{project['id']}").json()
        assert detail["duration_seconds"] > 0
        assert detail["clips"] == []


def test_invalid_youtube_url_is_rejected(isolated_settings: Path):
    with TestClient(app) as client:
        response = client.post(
            "/api/projects",
            data={"name": "Bad URL", "category": "Podcasts and interviews", "source_url": "https://example.com/video", "engine": "reap"},
        )
        assert response.status_code == 422
        assert "YouTube" in response.json()["detail"]


def test_duration_window_validation(isolated_settings: Path):
    with TestClient(app) as client:
        response = client.post(
            "/api/projects",
            data={"name": "Bad duration", "category": "Podcasts and interviews", "source_url": "https://youtu.be/demo", "engine": "reap", "authorize_external_processing": "true", "min_duration": "60", "max_duration": "30"},
        )
        assert response.status_code == 422
