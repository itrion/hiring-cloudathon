from __future__ import annotations

from fastapi import FastAPI, HTTPException
from fastapi.responses import PlainTextResponse

from .job_queue import queue
from .run_service import get_logs, get_run, list_artifacts, start_run
from .schemas import RunRequest

app = FastAPI(title="screenrun-api", version="0.1")


@app.get("/health")
def health():
    return {"ok": True}


@app.post("/run")
def run(body: RunRequest):
    try:
        run_id = start_run(body.repoUrl, queue)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    return {"runId": run_id, "status": "QUEUED"}


@app.get("/runs/{run_id}")
def get_run_status(run_id: str):
    run = get_run(run_id)
    if not run:
        raise HTTPException(status_code=404, detail="run not found")
    return run


@app.get("/runs/{run_id}/logs", response_class=PlainTextResponse)
def get_run_logs(run_id: str):
    logs = get_logs(run_id)
    if logs is None:
        raise HTTPException(status_code=404, detail="logs not found")
    return logs


@app.get("/runs/{run_id}/artifacts")
def get_run_artifacts(run_id: str):
    art = list_artifacts(run_id)
    if not art:
        raise HTTPException(status_code=404, detail="run not found")
    return art
