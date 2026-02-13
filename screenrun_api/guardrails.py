from __future__ import annotations

from typing import Iterable

from .schemas import Plan

ALLOWED_IMAGES = {
    "mcr.microsoft.com/dotnet/sdk:8.0",
    "maven:3-eclipse-temurin-21",
    "eclipse-temurin:21-jdk",
    "node:20-bullseye",
}

ALLOWED_BINARIES = {"dotnet", "mvn", "npm", "node", "./gradlew"}
DENY_TOKENS = {"curl", "wget", "ssh", "scp", "docker", "sudo", "apt", "apk", "brew"}
MAX_STEPS = 5
MAX_TIMEOUT = 900


class PlanInvalidError(ValueError):
    pass


def _contains_deny(tokens: Iterable[str]) -> bool:
    for t in tokens:
        low = t.lower()
        for deny in DENY_TOKENS:
            if deny in low:
                return True
    return False


def validate_plan(plan: Plan) -> None:
    if len(plan.steps) > MAX_STEPS:
        raise PlanInvalidError("Too many steps")

    for step in plan.steps:
        if step.image not in ALLOWED_IMAGES:
            raise PlanInvalidError(f"Image not allowed: {step.image}")
        if step.timeoutSeconds > MAX_TIMEOUT:
            raise PlanInvalidError("Step timeout too large")
        # Check commands
        if not step.commands:
            raise PlanInvalidError("Step missing commands")
        for cmd in step.commands:
            if not cmd:
                raise PlanInvalidError("Empty command")
            binary = cmd[0]
            if binary not in ALLOWED_BINARIES:
                raise PlanInvalidError(f"Command not allowed: {binary}")
            if _contains_deny(cmd):
                raise PlanInvalidError("Command contains denied token")
        # Check env + workdir for deny tokens
        if _contains_deny(step.env.keys()) or _contains_deny(step.env.values()):
            raise PlanInvalidError("Environment contains denied token")
        if _contains_deny([step.workdir, step.name]):
            raise PlanInvalidError("Step fields contain denied token")
