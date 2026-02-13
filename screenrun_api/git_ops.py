from __future__ import annotations

import re
import subprocess
from pathlib import Path

from .schemas import RunStatus

_RE_ALLOWED = re.compile(r"^https://(github|gitlab)\.com/[^\s]+\.git$")


class RepoValidationError(ValueError):
    pass


class RepoCloneError(RuntimeError):
    pass


def validate_repo_url(repo_url: str) -> None:
    if not _RE_ALLOWED.match(repo_url):
        raise RepoValidationError("Only public GitHub or GitLab https URLs ending with .git are allowed")


def clone_repo(repo_url: str, dest: Path) -> None:
    dest.parent.mkdir(parents=True, exist_ok=True)
    cmd = ["git", "clone", "--depth", "1", repo_url, str(dest)]
    proc = subprocess.run(cmd, capture_output=True, text=True)
    if proc.returncode != 0:
        raise RepoCloneError(proc.stderr.strip() or proc.stdout.strip() or "git clone failed")
