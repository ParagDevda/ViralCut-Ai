from __future__ import annotations

import time
from pathlib import Path
from typing import Any, Callable
from urllib.parse import urlparse

import httpx

from ..config import settings


class ReapError(RuntimeError):
    pass


class ReapClient:
    """Thin client for the documented Reap Automation REST API.

    This uses a separate API key from Codex MCP OAuth. No calls are made unless
    the user selects Reap processing and the backend has an API key.
    """

    def __init__(self, api_key: str | None = None, base_url: str | None = None):
        self.api_key = api_key or settings.reap_api_key
        if not self.api_key:
            raise ReapError("Reap API is not configured. Add REAP_API_KEY to the local .env file.")
        self.base_url = (base_url or settings.reap_api_base).rstrip("/")
        self.client = httpx.Client(
            headers={"Authorization": f"Bearer {self.api_key}", "Content-Type": "application/json"},
            timeout=httpx.Timeout(90.0, connect=20.0),
            follow_redirects=False,
        )

    def close(self) -> None:
        self.client.close()

    def _json(self, method: str, endpoint: str, **kwargs: Any) -> dict[str, Any]:
        try:
            response = self.client.request(method, f"{self.base_url}/{endpoint.lstrip('/')}", **kwargs)
        except httpx.HTTPError as exc:
            raise ReapError("Could not reach Reap. Check the network and Reap API status.") from exc
        if response.status_code >= 400:
            detail = ""
            try:
                body = response.json()
                detail = str(body.get("message") or body.get("error") or "")
            except ValueError:
                detail = response.text[:300]
            if response.status_code in (401, 403):
                raise ReapError("Reap rejected the API key or its permissions. Verify REAP_API_KEY in .env.")
            if response.status_code == 429:
                raise ReapError("Reap rate limit reached. Retry after the current limit window.")
            raise ReapError(f"Reap request failed ({response.status_code}){': ' + detail if detail else ''}")
        try:
            return response.json()
        except ValueError as exc:
            raise ReapError("Reap returned an unreadable response.") from exc

    def create_from_url(
        self,
        source_url: str,
        *,
        count: int,
        min_duration: int,
        max_duration: int,
        category: str,
    ) -> str:
        prompt = (
            f"Create {count} distinct short clips, each between {min_duration} and {max_duration} seconds. "
            f"The content category is {category}. Preserve enough context for each clip to stand alone, "
            "avoid misleading edits, and include complete sentences where possible."
        )
        result = self._json("POST", "create-clips", json={
            "sourceUrl": source_url,
            "exportOrientation": "portrait",
            "exportResolution": 1080,
            "clipDurations": [[min_duration, max_duration]],
            "prompt": prompt[:1000],
            "genre": "talking",
            "enableHighlights": True,
        })
        project_id = result.get("id") or result.get("projectId")
        if not project_id:
            raise ReapError("Reap accepted the request but returned no project ID.")
        return str(project_id)

    def create_from_file(
        self,
        source_path: str | Path,
        *,
        count: int,
        min_duration: int,
        max_duration: int,
        category: str,
    ) -> str:
        source = Path(source_path)
        if source.suffix.lower() not in {".mp4", ".mov"}:
            raise ReapError("Reap file upload accepts MP4 and MOV. Use local processing for other FFmpeg formats.")
        if source.stat().st_size > 5 * 1024 * 1024 * 1024:
            raise ReapError("Reap file uploads are limited to 5 GB.")
        upload = self._json("POST", "get-upload-url", json={"filename": source.name})
        upload_url = upload.get("uploadUrl")
        upload_id = upload.get("id")
        if not upload_url or not upload_id:
            raise ReapError("Reap did not return a valid upload URL and upload ID.")
        parsed = urlparse(str(upload_url))
        if parsed.scheme != "https" or not parsed.netloc:
            raise ReapError("Reap returned an invalid secure upload URL.")
        content_type = "video/quicktime" if source.suffix.lower() == ".mov" else "video/mp4"
        try:
            with source.open("rb") as file_stream:
                response = httpx.put(
                    str(upload_url), content=file_stream,
                    headers={"Content-Type": content_type},
                    timeout=httpx.Timeout(600.0, connect=30.0), follow_redirects=False,
                )
        except httpx.HTTPError as exc:
            raise ReapError("Uploading the video to Reap failed.") from exc
        if response.status_code >= 300:
            raise ReapError(f"Reap file upload failed ({response.status_code}).")
        prompt = (
            f"Create {count} distinct short clips, each between {min_duration} and {max_duration} seconds. "
            f"The content category is {category}. Preserve enough context for each clip to stand alone, "
            "avoid misleading edits, and include complete sentences where possible."
        )
        result = self._json("POST", "create-clips", json={
            "uploadId": str(upload_id),
            "exportOrientation": "portrait",
            "exportResolution": 1080,
            "clipDurations": [[min_duration, max_duration]],
            "prompt": prompt[:1000],
            "genre": "talking",
            "enableHighlights": True,
        })
        project_id = result.get("id") or result.get("projectId")
        if not project_id:
            raise ReapError("Reap accepted the request but returned no project ID.")
        return str(project_id)

    def wait_for_project(
        self,
        project_id: str,
        progress: Callable[[str], None],
        max_wait_seconds: int = 3 * 60 * 60,
    ) -> dict[str, Any]:
        deadline = time.monotonic() + max_wait_seconds
        while time.monotonic() < deadline:
            state = self._json("GET", "get-project-status", params={"projectId": project_id})
            status = str(state.get("status", "unknown")).lower()
            progress(status)
            if status == "completed":
                return state
            if status in {"failed", "cancelled", "invalid", "expired"}:
                message = state.get("error") or state.get("message") or status
                raise ReapError(f"Reap processing {status}: {message}")
            time.sleep(10)
        raise ReapError("Reap processing exceeded the three-hour wait window. Check the Reap project status and retry.")

    def get_clips(self, project_id: str) -> list[dict[str, Any]]:
        result = self._json("GET", "get-project-clips", params={"projectId": project_id, "page": 1, "pageSize": 100})
        clips = result.get("clips")
        if not isinstance(clips, list) or not clips:
            raise ReapError("Reap marked the project complete but returned no clips.")
        return clips

    def download_clip(self, clip_url: str, destination: str | Path) -> Path:
        parsed = urlparse(clip_url)
        if parsed.scheme != "https":
            raise ReapError("Reap returned a non-secure clip download URL.")
        target = Path(destination)
        target.parent.mkdir(parents=True, exist_ok=True)
        try:
            with httpx.stream("GET", clip_url, timeout=600.0, follow_redirects=False) as response:
                response.raise_for_status()
                with target.open("wb") as output:
                    for chunk in response.iter_bytes(1024 * 1024):
                        output.write(chunk)
        except (httpx.HTTPError, OSError) as exc:
            target.unlink(missing_ok=True)
            raise ReapError("Downloading a completed Reap clip failed.") from exc
        if not target.exists() or target.stat().st_size == 0:
            raise ReapError("The Reap clip download was empty.")
        return target
