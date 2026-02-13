from __future__ import annotations

import json
import os
from pathlib import Path
from typing import Iterable, List

from .schemas import ArtifactItem, Run

RUNS_DIR = Path("runs")
CACHE_DIR = RUNS_DIR / ".cache"


def ensure_base_dirs() -> None:
    RUNS_DIR.mkdir(exist_ok=True)
    CACHE_DIR.mkdir(parents=True, exist_ok=True)


def run_dir(run_id: str) -> Path:
    return RUNS_DIR / run_id


def repo_dir(run_id: str) -> Path:
    return run_dir(run_id) / "repo"


def request_path(run_id: str) -> Path:
    return run_dir(run_id) / "request.json"


def signals_path(run_id: str) -> Path:
    return run_dir(run_id) / "signals.json"


def plan_path(run_id: str) -> Path:
    return run_dir(run_id) / "plan.json"


def logs_path(run_id: str) -> Path:
    return run_dir(run_id) / "logs.txt"


def run_json_path(run_id: str) -> Path:
    return run_dir(run_id) / "run.json"


def atomic_write_json(path: Path, obj: object) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_suffix(path.suffix + ".tmp")
    with tmp.open("w", encoding="utf-8") as fh:
        json.dump(obj, fh, indent=2, default=str)
    tmp.replace(path)


def append_log(path: Path, text: str) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("a", encoding="utf-8") as fh:
        fh.write(text)
        if not text.endswith("\n"):
            fh.write("\n")


def load_run(run_id: str) -> Run | None:
    path = run_json_path(run_id)
    if not path.exists():
        return None
    data = json.loads(path.read_text(encoding="utf-8"))
    return Run.parse_obj(data)


def save_run(run: Run) -> None:
    atomic_write_json(run_json_path(run.runId), run.dict())


def list_artifacts(run_id: str) -> List[ArtifactItem]:
    base = run_dir(run_id)
    if not base.exists():
        return []
    items: List[ArtifactItem] = []
    for entry in base.iterdir():
        if entry.name == "repo":
            continue  # repo contents can be large; skip for artifact listing
        if entry.is_file():
            items.append(ArtifactItem(path=str(entry.relative_to(base)), size=entry.stat().st_size))
        elif entry.is_dir():
            total = sum(f.stat().st_size for f in entry.rglob("*") if f.is_file())
            items.append(ArtifactItem(path=str(entry.relative_to(base)) + "/", size=total))
    return items
