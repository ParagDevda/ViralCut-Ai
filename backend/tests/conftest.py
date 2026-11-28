from __future__ import annotations

import subprocess
from pathlib import Path

import pytest

from app.config import settings
from app.database import init_db


@pytest.fixture
def isolated_settings(tmp_path: Path):
    keys = ("database_path", "input_dir", "output_dir", "reports_dir")
    previous = {key: getattr(settings, key) for key in keys}
    for key, value in {
        "database_path": tmp_path / "meta" / "test.sqlite3",
        "input_dir": tmp_path / "Input",
        "output_dir": tmp_path / "Output",
        "reports_dir": tmp_path / "Reports",
    }.items():
        object.__setattr__(settings, key, value)
    settings.ensure_directories()
    init_db()
    yield tmp_path
    for key, value in previous.items():
        object.__setattr__(settings, key, value)


@pytest.fixture
def sample_video(tmp_path: Path) -> Path:
    path = tmp_path / "sample.mp4"
    subprocess.run(
        [
            "ffmpeg", "-hide_banner", "-loglevel", "error", "-y",
            "-f", "lavfi", "-i", "testsrc=size=640x360:rate=24",
            "-f", "lavfi", "-i", "sine=frequency=440:sample_rate=44100",
            "-t", "4", "-c:v", "libx264", "-pix_fmt", "yuv420p", "-c:a", "aac", str(path),
        ],
        check=True,
        capture_output=True,
        text=True,
        timeout=60,
    )
    return path
