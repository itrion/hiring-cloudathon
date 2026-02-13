from __future__ import annotations

import json
import os
from typing import Dict, Optional

from openai import OpenAI

from .schemas import Plan, PlanArtifacts, PlanDetected, PlanStep

COMMAND_CATALOG = """
Allowed docker images:
- mcr.microsoft.com/dotnet/sdk:8.0
- maven:3-eclipse-temurin-21
- eclipse-temurin:21-jdk
- node:20-bullseye

Allowed commands (argv arrays):
- dotnet: ["dotnet","restore"], ["dotnet","build","--nologo","-c","Release"], ["dotnet","test","--nologo","-c","Release","--verbosity","minimal"]
- maven: ["mvn","-q","test"] (only if pom.xml exists)
- gradle wrapper: ["./gradlew","test","--no-daemon"] (only if gradlew exists)
- node: if package-lock.json exists use ["npm","ci"] else ["npm","install"]; tests ["npm","test"]
"""

SYSTEM_PROMPT = """
You are an expert build planner. Produce ONLY a JSON object matching the provided schema. Choose commands strictly from the catalog. Do not invent binaries or images. Keep steps <=5 and timeouts <=900.
"""


class PlannerError(RuntimeError):
    pass


def _detect_ecosystem(signals: Dict) -> str:
    tree = signals.get("tree", []) if signals else []
    tree_lower = [p.lower() for p in tree]
    if any(p.endswith("package-lock.json") or p.endswith("package.json") for p in tree_lower):
        return "node"
    if any(p.endswith("pom.xml") for p in tree_lower):
        return "java"
    if any(p.endswith("gradlew") for p in tree_lower):
        return "java"
    return "dotnet"


def _fallback_plan(signals: Dict) -> Plan:
    ecosystem = _detect_ecosystem(signals)
    steps = []
    if ecosystem == "node":
        has_lock = any(p.endswith("package-lock.json") for p in signals.get("tree", []))
        install_cmd = ["npm", "ci"] if has_lock else ["npm", "install"]
        steps.append(
            PlanStep(
                name="Install deps",
                image="node:20-bullseye",
                commands=[install_cmd],
                timeoutSeconds=600,
            )
        )
        steps.append(
            PlanStep(
                name="Run tests",
                image="node:20-bullseye",
                commands=[["npm", "test"]],
                timeoutSeconds=900,
            )
        )
    elif ecosystem == "java":
        tree = signals.get("tree", [])
        if any(p.endswith("pom.xml") for p in tree):
            steps.append(
                PlanStep(
                    name="Maven test",
                    image="maven:3-eclipse-temurin-21",
                    commands=[["mvn", "-q", "test"]],
                    timeoutSeconds=900,
                )
            )
        else:
            steps.append(
                PlanStep(
                    name="Gradle test",
                    image="eclipse-temurin:21-jdk",
                    commands=[["./gradlew", "test", "--no-daemon"]],
                    timeoutSeconds=900,
                )
            )
    else:
        steps.append(
            PlanStep(
                name="Restore",
                image="mcr.microsoft.com/dotnet/sdk:8.0",
                commands=[["dotnet", "restore"]],
                timeoutSeconds=600,
            )
        )
        steps.append(
            PlanStep(
                name="Build",
                image="mcr.microsoft.com/dotnet/sdk:8.0",
                commands=[["dotnet", "build", "--nologo", "-c", "Release"]],
                timeoutSeconds=900,
            )
        )
        steps.append(
            PlanStep(
                name="Test",
                image="mcr.microsoft.com/dotnet/sdk:8.0",
                commands=[["dotnet", "test", "--nologo", "-c", "Release", "--verbosity", "minimal"]],
                timeoutSeconds=900,
            )
        )

    detected = PlanDetected(ecosystem=ecosystem, confidence=0.6)
    artifacts = PlanArtifacts(logFiles=["logs.txt"], reportFile="run.json")
    return Plan(version="1", detected=detected, summary=f"Run {ecosystem} tests", steps=steps, artifacts=artifacts)


def generate_plan(repo_url: str, signals: Dict) -> Plan:
    api_key = os.getenv("OPENAI_API_KEY")
    if not api_key:
        return _fallback_plan(signals)

    client = OpenAI()
    user_prompt = {
        "role": "user",
        "content": json.dumps(
            {
                "intent": "build_and_unit_test",
                "command_catalog": COMMAND_CATALOG,
                "constraints": {"max_steps": 5, "timeout_seconds": 900},
                "repoUrl": repo_url,
                "signals": signals,
                "schema": "Plan(version, detected{ecosystem,confidence}, summary, steps[], artifacts{logFiles, reportFile})",
            }
        ),
    }

    try:
        resp = client.chat.completions.create(
            model="gpt-4o-mini",
            messages=[{"role": "system", "content": SYSTEM_PROMPT}, user_prompt],
            response_format={"type": "json_object"},
            temperature=0.2,
        )
        content = resp.choices[0].message.content
        if not content:
            raise PlannerError("Empty planner response")
        return Plan.parse_raw(content)
    except Exception as exc:  # pylint: disable=broad-except
        # Fallback to deterministic plan to avoid total failure
        return _fallback_plan(signals)
