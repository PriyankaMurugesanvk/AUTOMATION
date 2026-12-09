"""FastAPI server for the dashboard. Run from the backend folder: uvicorn app.main:app --port 8000"""
import logging
from contextlib import asynccontextmanager
from typing import Literal

from fastapi import BackgroundTasks, FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel

from .config import get_settings
from .pipeline import google_services
from .pipeline.meta import MetaClient
from .pipeline.runner import is_running, load_runs, run_pipeline
from .scheduler import start_scheduler

logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s: %(message)s")


@asynccontextmanager
async def lifespan(_: FastAPI):
    scheduler = start_scheduler()
    yield
    if scheduler:
        scheduler.shutdown(wait=False)


app = FastAPI(title="Tech News Automation", lifespan=lifespan)
app.add_middleware(
    CORSMiddleware,
    allow_origins=["http://localhost:5173", "http://127.0.0.1:5173"],
    allow_methods=["*"],
    allow_headers=["*"],
)


class RunRequest(BaseModel):
    mode: Literal["preview", "publish"] = "preview"
    # Publishing posts for real, so the dashboard has to send this explicitly
    confirm: bool = False


@app.get("/api/status")
def status():
    s = get_settings()
    return {
        "auto_post": s.auto_post,
        "timezone": s.timezone,
        "running": is_running(),
        "configured": {
            "meta": bool(s.meta_access_token),
            "sarvam": bool(s.sarvam_api_key),
            "gemini": bool(s.gemini_api_key),
            "dailydev": bool(s.dailydev_token),
            "google": s.path(s.google_token_file).exists(),
        },
    }


@app.get("/api/runs")
def runs():
    return load_runs()


@app.get("/api/runs/{run_id}")
def run_detail(run_id: str):
    run = next((r for r in load_runs() if r["id"] == run_id), None)
    if not run:
        raise HTTPException(404, "Run not found")
    return run


@app.post("/api/runs", status_code=202)
def start_run(req: RunRequest, background: BackgroundTasks):
    if req.mode == "publish" and not req.confirm:
        raise HTTPException(400, "Publishing posts to Instagram and Facebook; send confirm=true to go ahead.")
    if is_running():
        raise HTTPException(409, "A run is already in progress.")
    background.add_task(run_pipeline, req.mode, "manual")
    return {"started": True, "mode": req.mode}


@app.get("/api/posts")
def posts():
    try:
        return list(reversed(google_services.read_posts()))
    except Exception as e:  # noqa: BLE001
        raise HTTPException(503, f"Could not read the Google Sheet: {e}") from e


@app.get("/api/stats")
def stats():
    client = MetaClient()
    try:
        return {"instagram": client.instagram_stats(), "facebook": client.facebook_stats()}
    except Exception as e:  # noqa: BLE001
        raise HTTPException(503, str(e)) from e
    finally:
        client.close()


@app.get("/api/checks/meta")
def check_meta():
    client = MetaClient()
    try:
        return client.check()
    except Exception as e:  # noqa: BLE001
        raise HTTPException(503, str(e)) from e
    finally:
        client.close()
