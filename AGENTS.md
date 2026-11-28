# ViralCut AI — Project Instructions

## Product goal
Build a modular application that turns authorized YouTube sources or user-provided local video files into reviewable short-form clips for YouTube Shorts, Instagram Reels, and TikTok. Support the content categories and requirements in `docs/ROADMAP.md` and `README.md`.

## Architecture principles
- Keep input, transcription, analysis/selection, editing, captions, metadata, exports, and publishing adapters in separate backend services.
- Treat Reap MCP as an optional adapter. Inspect its live tool documentation before use; never guess tool names, schemas, or capabilities. Keep a local FFmpeg path for supported operations.
- Do not bypass source restrictions or process content without authorization. Do not automatically publish in the initial release.
- Store project state and clip metadata in SQLite. Use asynchronous jobs for long-running work and report real status only.
- Keep credentials out of source code and logs. Read secrets from environment variables; `.env.example` contains placeholders only.
- Preserve source media. Write generated artifacts under `Output/<project>/` and validate outputs before reporting success.
- Keep branding configurable and avoid category-specific assumptions in core processing.

## Development workflow
- Follow the phased plan in `docs/ROADMAP.md`. Complete Phase 1 before starting Phase 2.
- Add focused tests for implemented services and report what was actually run. Never claim a feature or test works without evidence.
- Use clear types, input validation, structured errors, and small reusable modules.
- Do not make paid API calls, buy services, or publish content without explicit approval.
