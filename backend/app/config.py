from __future__ import annotations

import os
from dataclasses import dataclass
from pathlib import Path

from dotenv import load_dotenv

ROOT_DIR = Path(__file__).resolve().parents[2]
load_dotenv(ROOT_DIR / ".env")


def _path_from_env(key: str, fallback: Path) -> Path:
    value = os.getenv(key)
    path = Path(value) if value else fallback
    return path if path.is_absolute() else ROOT_DIR / path


@dataclass(frozen=True)
class Settings:
    app_name: str = "ViralCut AI"
    database_path: Path = _path_from_env("DATABASE_PATH", ROOT_DIR / "Metadata" / "viralcut_ai.sqlite3")
    input_dir: Path = _path_from_env("INPUT_DIR", ROOT_DIR / "Input")
    output_dir: Path = _path_from_env("OUTPUT_DIR", ROOT_DIR / "Output")
    reports_dir: Path = _path_from_env("REPORTS_DIR", ROOT_DIR / "Reports")
    whisper_model: str = os.getenv("WHISPER_MODEL", "base")
    max_upload_bytes: int = int(os.getenv("MAX_UPLOAD_BYTES", str(5 * 1024 * 1024 * 1024)))
    reap_api_key: str | None = os.getenv("REAP_API_KEY") or None
    reap_api_base: str = os.getenv("REAP_API_BASE", "https://public.reap.video/api/v1/automation")
    allowed_origins: tuple[str, ...] = tuple(
        origin.strip()
        for origin in os.getenv("ALLOWED_ORIGINS", "http://localhost:5173,http://127.0.0.1:5173").split(",")
        if origin.strip()
    )

    def ensure_directories(self) -> None:
        for path in (self.database_path.parent, self.input_dir, self.output_dir, self.reports_dir):
            path.mkdir(parents=True, exist_ok=True)


settings = Settings()
