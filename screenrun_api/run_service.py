from __future__ import annotations

import json
import traceback
import uuid
from datetime import datetime
from pathlib import Path
from typing import Dict

from . import storage
from .docker_runner import run_plan
from .git_ops import RepoCloneError, RepoValidationError, clone_repo, validate_repo_url
from .guardrails import PlanInvalidError, validate_plan
from .planner import PlannerError, generate_plan
from .schemas import Plan, Run, RunStatus
from .signals import collect_signals


def _now() -> datetime:
    return datetime.utcnow()


def start_run(repo_url: str, queue) -> str:
    validate_repo_url(repo_url)
    storage.ensure_base_dirs()
    run_id = uuid.uuid4().hex

    run = Run(
        runId=run_id,
        repoUrl=repo_url,
        status=RunStatus.QUEUED,
        createdAt=_now(),
    )
    storage.atomic_write_json(storage.request_path(run_id), {"repoUrl": repo_url})
    storage.save_run(run)

    queue.submit(run_id, lambda: _execute_run(run_id, repo_url))
    return run_id


def _update_run(run: Run, **updates) -> Run:
    for key, value in updates.items():
        setattr(run, key, value)
    storage.save_run(run)
    return run


def _execute_run(run_id: str, repo_url: str) -> None:
    run = storage.load_run(run_id)
    if not run:
        run = Run(runId=run_id, repoUrl=repo_url, status=RunStatus.QUEUED, createdAt=_now())
    log_path = storage.logs_path(run_id)
    repo_path = storage.repo_dir(run_id)

    try:
        _update_run(run, status=RunStatus.RUNNING, startedAt=_now())

        # Clone repo
        try:
            clone_repo(repo_url, repo_path)
        except (RepoValidationError, RepoCloneError) as exc:
            storage.append_log(log_path, f"Clone failed: {exc}")
            _update_run(run, status=RunStatus.ERROR_CLONE, endedAt=_now())
            return

        # Collect signals
        signals = collect_signals(repo_path)
        storage.atomic_write_json(storage.signals_path(run_id), signals)
        notes = {
            "hasPackageLock": any(p.endswith("package-lock.json") for p in signals.get("tree", [])),
            "hasPom": any(p.endswith("pom.xml") for p in signals.get("tree", [])),
            "hasGradleWrapper": any(p.endswith("gradlew") for p in signals.get("tree", [])),
        }
        run.notes.update({k: str(v) for k, v in notes.items()})
        _update_run(run, notes=run.notes)

        # Plan
        plan = generate_plan(repo_url, signals)
        storage.atomic_write_json(storage.plan_path(run_id), json.loads(plan.json()))

        # Guardrails
        try:
            validate_plan(plan)
        except PlanInvalidError as exc:
            storage.append_log(log_path, f"Plan invalid: {exc}")
            _update_run(run, status=RunStatus.ERROR_PLAN_INVALID, endedAt=_now())
            return

        # Execute plan
        step_results = run_plan(plan, repo_path, log_path)
        run.steps = step_results
        run.detectedEcosystem = plan.detected.ecosystem

        final_status = RunStatus.PASS if step_results and step_results[-1].exitCode == 0 else RunStatus.FAIL
        _update_run(run, status=final_status, endedAt=_now())
    except Exception as exc:  # pylint: disable=broad-except
        storage.append_log(log_path, f"Unhandled error: {exc}\n{traceback.format_exc()}")
        _update_run(run, status=RunStatus.ERROR_INFRA, endedAt=_now())


def get_run(run_id: str) -> Run | None:
    return storage.load_run(run_id)


def get_logs(run_id: str) -> str | None:
    path = storage.logs_path(run_id)
    if not path.exists():
        return None
    return path.read_text(encoding="utf-8", errors="ignore")


def list_artifacts(run_id: str):
    return storage.list_artifacts(run_id)
