from __future__ import annotations

from typing import Literal

from pydantic import BaseModel, Field, model_validator

Category = Literal[
    "Motivation and self-improvement",
    "Podcasts and interviews",
    "Business and finance",
    "Technology and AI",
    "Education and tutorials",
    "Entertainment",
    "General conversations",
]
Platform = Literal["YouTube Shorts", "Instagram Reels", "TikTok", "Multiple"]
Language = Literal["auto", "en", "hi"]
CaptionStyle = Literal["bold", "clean", "highlight"]
Engine = Literal["local", "reap"]


class ReviewUpdate(BaseModel):
    approved: bool


class Branding(BaseModel):
    brand_name: str = Field(default="", max_length=80)
    caption_font: str = Field(default="Arial", max_length=80)
    caption_color: str = Field(default="#FFFFFF", pattern=r"^#[0-9A-Fa-f]{6}$")
    highlight_color: str = Field(default="#FFD84D", pattern=r"^#[0-9A-Fa-f]{6}$")
    watermark_path: str = Field(default="", max_length=400)
    intro_path: str = Field(default="", max_length=400)
    outro_path: str = Field(default="", max_length=400)


class ProjectOptions(BaseModel):
    name: str = Field(min_length=1, max_length=100)
    category: Category
    target_platform: Platform = "YouTube Shorts"
    clip_count: int = Field(default=5, ge=1, le=10)
    min_duration: int = Field(default=30, ge=10, le=180)
    max_duration: int = Field(default=60, ge=10, le=180)
    subtitle_language: Language = "auto"
    caption_style: CaptionStyle = "bold"
    engine: Engine = "local"
    authorize_external_processing: bool = False

    @model_validator(mode="after")
    def valid_duration_window(self) -> "ProjectOptions":
        if self.min_duration > self.max_duration:
            raise ValueError("Minimum clip duration must not exceed maximum duration")
        return self
