# ViralCut AI

ViralCut AI is planned as a modular application for analyzing authorized videos, selecting context-complete short moments, and preparing vertical clips with synchronized captions and relevant metadata. The first version is designed for human review and download; publishing is out of scope.

## Architecture

```mermaid
flowchart TD
    A[YouTube URL or local video] --> B[Video Input Module]
    B --> C[Video Analyzer]
    C --> D[Speech Transcription]
    D --> E[AI Selection]
    E --> F[Best Moments Finder]
    F --> G[Editing Adapter]
    G -. optional, inspect live tools .-> H[Reap MCP]
    G --> I[Local FFmpeg fallback]
    H --> J[Clip, caption, reframing operations]
    I --> J
    J --> K[Metadata AI]
    K --> L[Titles, description, hashtags, hook]
    L --> M[Validated final output + report]
    M --> N[Human review and download]
    N -. later, official APIs only .-> O[YouTube Shorts / Instagram Reels / TikTok]
```

The backend will separate video input, transcription, analysis and clip selection, editing, subtitle generation, metadata generation, export management, and future publishing adapters. FastAPI will expose the API, SQLite will store project state, and a job layer will handle long-running processing. The React/Tailwind frontend will show dashboard status, project configuration, real processing progress, and clip review controls. Reap MCP is optional: its capabilities must be verified from the connected tool documentation before integration; FFmpeg provides the local processing path where practical.

## Planned repository layout

- `frontend/` — React and Tailwind dashboard (Phase 7).
- `backend/app/` — FastAPI APIs, schemas, models, utilities, and modular services.
- `backend/tests/` — focused backend tests.
- `Input/` — optional user-managed source files; do not commit media.
- `Output/` — generated project exports; do not commit media.
- `Assets/` — configurable brand assets.
- `Metadata/`, `Reports/` — generated metadata and processing reports.
- `docs/` — architecture and development roadmap.

## Environment prerequisites

Detected in the current Windows environment: Python 3.12.3, Node.js 24.14.0, npm 11.19.1, FFmpeg/FFprobe 9.1, and Git 2.44.0. Backend and frontend application dependencies have not been installed yet. Reap MCP is registered in the user-level Codex configuration, and the interactive OAuth login completed on 2026-11-28. This chat session has not refreshed its MCP tool catalog; restart Codex or open a fresh session to load and inspect the Reap tools. No Reap credentials are stored in this repository.

## Setup

Phase 1 establishes the structure and documentation only. There is no runnable application or dependency manifest yet. After the backend and frontend phases add their manifests, their setup and run commands will be documented here. Do not put real secrets in `.env.example`; create a local `.env` from it when configuration is introduced.

## Safety and scope

Use only authorized sources. Do not circumvent access controls or download copyrighted videos without authorization. Keep source media unchanged. The initial version generates downloadable assets and metadata for review; it does not publish, schedule, or alter public content. Never claim engagement scores predict virality.


