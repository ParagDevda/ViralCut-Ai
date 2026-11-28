from __future__ import annotations

from pathlib import Path

import pytest

from app.services.captions import make_caption_cues, write_srt
from app.services.reap_client import ReapClient, ReapError
from app.services.selection import select_candidates
from app.services.validators import MediaValidationError, is_youtube_url, probe_video, safe_filename
from app.services.video import render_clip


def test_youtube_url_validation():
    assert is_youtube_url("https://www.youtube.com/watch?v=abc123")
    assert is_youtube_url("https://youtu.be/abc123")
    assert is_youtube_url("https://youtube.com/shorts/abc123")
    assert not is_youtube_url("https://example.com/watch?v=abc123")
    assert not is_youtube_url("javascript:alert(1)")


def test_filename_is_sanitized():
    assert safe_filename("../../secret clip.mp4") == "secret clip.mp4"
    assert safe_filename("C:\\temp\\sample.mov") == "sample.mov"


def test_probe_video_reports_audio(sample_video: Path):
    info = probe_video(sample_video)
    assert info["duration"] == pytest.approx(4, abs=0.2)
    assert info["width"] == 640
    assert info["height"] == 360
    assert info["has_audio"] is True


def test_probe_video_rejects_missing_file(tmp_path: Path):
    with pytest.raises(MediaValidationError, match="missing"):
        probe_video(tmp_path / "missing.mp4")


def test_local_selection_keeps_duration_context():
    source = (
        "Why does a useful morning routine matter? It helps people protect their attention. "
        "The important part is deciding what deserves your best energy before the day gets busy. "
        "For example, you can write down one clear goal and finish it before opening your messages. "
        "That small change makes it easier to focus, learn, and feel proud of the progress you made."
    )
    tokens = source.split()
    words = []
    for index, token in enumerate(tokens):
        start = index * 0.62
        words.append({"start": start, "end": start + 0.52, "word": (" " if index else "") + token})
    selected = select_candidates(words, "Motivation and self-improvement", 2, 15, 40)
    assert selected
    assert all(15 <= item["duration"] <= 40 for item in selected)
    assert all(0 <= item["score"] <= 10 for item in selected)
    assert all(set(item["score_breakdown"]) >= {"hook", "relevance", "information", "emotion", "standalone", "story", "ending"} for item in selected)


def test_caption_cues_are_clipped_to_original_timestamps(tmp_path: Path):
    words = [
        {"start": 10.0, "end": 10.4, "word": "This"},
        {"start": 10.45, "end": 10.8, "word": " is"},
        {"start": 10.9, "end": 11.3, "word": " useful."},
    ]
    cues = make_caption_cues(words, 10.2, 12)
    assert cues[0]["start"] == pytest.approx(0)
    assert cues[-1]["end"] < 2
    output = write_srt(cues, tmp_path / "clip.srt")
    assert "00:00:00," in output.read_text(encoding="utf-8-sig")
    assert "useful." in output.read_text(encoding="utf-8-sig")


def test_reap_requires_api_key(monkeypatch: pytest.MonkeyPatch):
    from types import SimpleNamespace
    monkeypatch.setattr("app.services.reap_client.settings", SimpleNamespace(reap_api_key=None, reap_api_base="https://public.reap.video/api/v1/automation"))
    with pytest.raises(ReapError, match="REAP_API_KEY"):
        ReapClient()


def test_ffmpeg_render_produces_valid_vertical_output(sample_video: Path, tmp_path: Path):
    srt = tmp_path / "captions.srt"
    srt.write_text("1\n00:00:00,000 --> 00:00:02,500\nA test caption.\n", encoding="utf-8")
    rendered = render_clip(sample_video, tmp_path / "clip.mp4", srt, 0, 3, "clean")
    assert rendered["width"] == 1080
    assert rendered["height"] == 1920
    assert 2.8 <= rendered["duration"] <= 3.2
