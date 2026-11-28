# ViralCut AI

ViralCut AI turns authorized long-form video into short vertical clips for review and download. The current MVP includes a FastAPI backend, SQLite project storage, a React/Tailwind dashboard, local FFmpeg rendering, optional local speech transcription, a rule-based editorial selector, metadata/report generation, and an opt-in Reap Automation API adapter.

## Architecture

```mermaid
flowchart TD
    A[YouTube URL or local upload] --> B[Input validation and FFprobe]
    B --> C{Processing choice}
    C -->|Local upload| D[Local Whisper transcription]
    D --> E[Contextual candidate scoring]
    E --> F[Face-aware crop + FFmpeg captions]
    C -->|Reap API, explicit consent| G[Reap clipping / captions / reframing]
    F --> H[Metadata + SRT + report]
    G --> H
    H --> I[SQLite project and clip records]
    I --> J[React dashboard: preview, approve/reject, download]
    J -. future, official platform APIs .-> K[YouTube Shorts / Instagram Reels / TikTok]
```

Codex’s Reap MCP OAuth is for agent tools. The application backend uses Reap’s separate REST API key, stored only in the local `.env`. The Reap mode stays disabled until that key is configured and each project explicitly authorizes external processing. The default local path makes no third-party processing calls. The API follows Reap’s official upload, create-clips, status, and results workflow; it does not publish content.

## Requirements

- Windows, macOS, or Linux
- Python 3.12+
- Node.js 20+
- FFmpeg and FFprobe on `PATH`
- Network access for dependency installation and the first local Whisper model download
- Reap is optional. Its API requires an API key and an active plan; calls may use plan/media credits.

## Install

From the repository root in PowerShell:

```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install --upgrade pip
python -m pip install -r backend\requirements-dev.txt
python -m pip install -r backend\requirements-ai.txt
npm --prefix frontend install
Copy-Item .env.example .env
```

The AI requirements install `faster-whisper` and OpenCV for local speech recognition and face-aware framing. The multilingual `base` model downloads from the model registry the first time a local job runs; set `WHISPER_MODEL` in `.env` to `tiny`, `base`, `small`, or another Faster Whisper model size if you want to change the local model. No paid model API is used by the local path.

To use Reap’s backend API, create an API key in Reap’s **Settings → API Keys** and add it to `.env` as `REAP_API_KEY=...`. Do not paste it into chat or commit `.env`. Reap MCP OAuth does not substitute for this API key. See [Reap API authentication](https://docs.reap.video/api-reference/2_authentication). Reap processes YouTube URLs directly; local files sent to Reap are uploaded to the service only after the user checks the project consent box.

## Run

Start the backend from the repository root:

```powershell
python -m uvicorn app.main:app --app-dir backend --reload --host 127.0.0.1 --port 8000
```

In a second terminal, start the frontend:

```powershell
npm --prefix frontend run dev
```

Open <http://127.0.0.1:5173>. The API is available at <http://127.0.0.1:8000/api/health>; interactive API docs are at <http://127.0.0.1:8000/docs>.

## Local workflow and known limitations

- Local processing accepts common FFmpeg formats, keeps the original under `Input/`, transcribes on the device, ranks complete transcript windows, writes SRT captions, and renders 1080x1920 MP4 clips.
- Local moment selection uses transparent editorial heuristics over the transcript. It does not claim to predict virality. Reap mode uses Reap’s AI selection and may include Reap’s own estimate.
- Local transcription requires the optional AI dependencies. The first run needs network access to fetch the selected model; later inference runs locally.
- Face-aware crop uses OpenCV face detection when available and falls back to center crop. Local renders apply the configured brand name and caption colors. Logo image, intro and outro settings are retained for future support but are not applied yet.
- The job queue is process-local for this MVP. Restarting the API marks interrupted jobs failed so they can be retried. For production, move jobs to a durable queue and add authentication, user isolation, rate limits, retention controls, and managed storage.
- Publishing and scheduling are deliberately not implemented. Review and download clips first.

## Project outputs

Each processed project is written under `Output/<project>/`:

- `Clip_01.mp4`, `Clip_02.mp4`, …
- `captions_01.srt`, `captions_02.srt`, … (local mode)
- `transcript.json` (local mode)
- `metadata.json`
- `report.txt`

SQLite lives under `Metadata/`; a report copy lives under `Reports/`. Generated media, databases, local secrets, Python environments, and frontend dependencies are ignored by Git.

## Verify

```powershell
python -m pytest backend\tests -q
npm --prefix frontend run build
```

The backend tests cover URL/file validation, SQLite/API creation, selection and subtitle helpers, and an FFmpeg vertical-render smoke test. They do not call Reap or require a Reap API key.

## Roadmap and commits

See [docs/ROADMAP.md](docs/ROADMAP.md). Keep Git checkpoints grouped by completed phase. Never commit `.env`, API keys, source footage, generated clips, or local databases.
