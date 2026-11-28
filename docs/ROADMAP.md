# Development Roadmap

## Phase 1 — Environment and scaffolding (current)
- Inspect OS, available runtimes, FFmpeg/FFprobe, Git, and repository state.
- Establish top-level folders and permanent project guidance.
- Record the product architecture and staged implementation plan.
- Check whether Reap MCP tools are available; do not assume an API when absent.

## Phase 2 — Backend setup and video input
- Add a Python environment and FastAPI application structure.
- Define project/source schemas and SQLite persistence.
- Validate local file types and YouTube URL shape; use authorized source access only.
- Return actionable errors and store uploads without changing originals.

## Phase 3 — Editing adapter and media inspection
- Inspect the actual Reap MCP tools and documentation when connected.
- Implement only operations the documented integration supports.
- Add FFmpeg/FFprobe local fallback capabilities and clear capability/error reporting.

## Phase 4 — Transcription and clip selection
- Add local transcription fallback and language detection where feasible.
- Analyze complete available context and identify 5–10 candidate moments by default.
- Keep configurable duration limits and original timestamps; score hook, relevance, value, emotion, context, completeness, and ending without claiming virality prediction.

## Phase 5 — Captions, reframing, and export
- Generate synchronized captions with English/Hindi options and configurable styles.
- Render vertical 9:16 output, aiming for 1080x1920 when supported; validate dimensions, duration, and file integrity.
- Keep the source untouched and organize output by project.

## Phase 6 — Metadata generation
- Generate three title options, a recommendation, relevant description and hashtags, opening hook, timestamps, category, and suggested platform.
- Validate metadata against the selected clip content and persist it with the export.

## Phase 7 — React dashboard
- Build dashboard, new-project form, truthful asynchronous processing status, and clip review.
- Include approve/reject and regenerate controls; downloads remain available for reviewed outputs.

## Phase 8 — Testing and optimization
- Test URL and file validation, unsupported formats, missing audio, transcription errors, editing adapter failures, render failures, missing dependencies, and empty metadata.
- Verify rendered files with FFprobe/FFmpeg and report only observed results.

## Phase 9 — Documentation and deployment preparation
- Document configuration, setup, operations, limitations, and deployment requirements.
- Keep publishing out of scope until official platform APIs and explicit approval are available.

## Current environment notes
- Windows 10 (PowerShell 7.6.9), Python 3.12.3, Node.js 24.14.0, npm 11.19.1, FFmpeg/FFprobe 9.1, Git 2.44.0.
- The official Reap MCP endpoint is registered in user-level Codex configuration and OAuth login completed on 2026-11-28. The current chat tool catalog did not refresh; load a fresh Codex session to inspect the actual tools and schemas before integrating them. Credentials remain outside the repository.
- Phase 1 creates scaffolding and docs only; application dependencies and run commands will be added in later phases.


