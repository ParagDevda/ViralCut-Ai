from __future__ import annotations

from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import RedirectResponse

from . import database
from .api.routes import router
from .config import settings


@asynccontextmanager
async def lifespan(_: FastAPI):
    settings.ensure_directories()
    database.init_db()
    # The MVP job queue is process-local. Mark interrupted jobs explicitly after a restart.
    for project in database.list_projects():
        if project["status"] in {"queued", "processing"}:
            database.update_project(
                project["id"], status="failed", stage="Interrupted",
                error="The API restarted while this job was running. Retry the project to resume processing.",
            )
    yield


app = FastAPI(title=settings.app_name, version="0.1.0", lifespan=lifespan)
app.add_middleware(
    CORSMiddleware,
    allow_origins=list(settings.allowed_origins),
    allow_credentials=False,
    allow_methods=["GET", "POST", "PUT", "PATCH", "OPTIONS"],
    allow_headers=["Content-Type"],
)
app.include_router(router)


@app.get("/", include_in_schema=False)
def root() -> RedirectResponse:
    return RedirectResponse("/docs")
