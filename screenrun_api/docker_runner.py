from __future__ import annotations

import subprocess
import time
from pathlib import Path
from typing import List

from .schemas import Plan, RunStepResult
from .storage import append_log, CACHE_DIR


CACHE_MAP = {
    "mcr.microsoft.com/dotnet/sdk:8.0": [(CACHE_DIR / "nuget", "/root/.nuget/packages")],
    "node:20-bullseye": [(CACHE_DIR / "npm", "/root/.npm")],
    "maven:3-eclipse-temurin-21": [(CACHE_DIR / "m2", "/root/.m2")],
    # Gradle cache optional, omitted for MVP
}


def _format_header(title: str) -> str:
    bar = "=" * 20
    return f"\n{bar} {title} {bar}\n"


def run_plan(plan: Plan, repo_path: Path, log_path: Path) -> List[RunStepResult]:
    results: List[RunStepResult] = []

    repo_mount = str(repo_path.resolve())

    for step in plan.steps:
        step_start = time.time()
        step_result = RunStepResult(name=step.name, image=step.image, commands=step.commands)
        append_log(log_path, _format_header(f"STEP: {step.name}"))
        exit_code = 0
        for cmd in step.commands:
            append_log(log_path, _format_header("COMMAND " + " ".join(cmd)))
            docker_cmd = [
                "docker",
                "run",
                "--rm",
                "--cpus=2",
                "--memory=4g",
                "-v",
                f"{repo_mount}:/repo",
                "-w",
                step.workdir or "/repo",
            ]

            for host, container in CACHE_MAP.get(step.image, []):
                host.mkdir(parents=True, exist_ok=True)
                docker_cmd.extend(["-v", f"{host}:{container}"])

            for key, value in step.env.items():
                docker_cmd.extend(["-e", f"{key}={value}"])

            docker_cmd.append(step.image)
            docker_cmd.extend(cmd)

            try:
                proc = subprocess.run(
                    docker_cmd,
                    capture_output=True,
                    text=True,
                    timeout=step.timeoutSeconds,
                )
                append_log(log_path, proc.stdout)
                append_log(log_path, proc.stderr)
                exit_code = proc.returncode
                if exit_code != 0:
                    break
            except subprocess.TimeoutExpired as exc:
                append_log(log_path, f"Command timed out after {step.timeoutSeconds}s: {' '.join(cmd)}")
                exit_code = -1
                break
        step_result.exitCode = exit_code
        step_result.durationSeconds = round(time.time() - step_start, 2)
        results.append(step_result)
        if exit_code != 0:
            break

    return results
