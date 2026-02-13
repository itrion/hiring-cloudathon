from __future__ import annotations

from datetime import datetime
from enum import StrEnum
from typing import Dict, List, Literal, Optional

from pydantic import BaseModel, Field, validator


AllowedEcosystem = Literal["dotnet", "java", "node"]


class RunStatus(StrEnum):
    QUEUED = "QUEUED"
    RUNNING = "RUNNING"
    PASS = "PASS"
    FAIL = "FAIL"
    ERROR_CLONE = "ERROR_CLONE"
    ERROR_PLAN_INVALID = "ERROR_PLAN_INVALID"
    ERROR_INFRA = "ERROR_INFRA"


class PlanDetected(BaseModel):
    ecosystem: AllowedEcosystem
    confidence: float = Field(ge=0.0, le=1.0)


class PlanStep(BaseModel):
    name: str
    image: str
    workdir: str = "/repo"
    env: Dict[str, str] = Field(default_factory=dict)
    commands: List[List[str]]
    timeoutSeconds: int = Field(default=300, gt=0)


class PlanArtifacts(BaseModel):
    logFiles: List[str]
    reportFile: Optional[str] = None


class Plan(BaseModel):
    version: str
    detected: PlanDetected
    summary: str
    steps: List[PlanStep]
    artifacts: PlanArtifacts

    @validator("version")
    def check_version(cls, v: str) -> str:
        if v != "1":
            raise ValueError("Unsupported plan version")
        return v

    class Config:
        extra = "forbid"


class RunStepResult(BaseModel):
    name: str
    image: str
    commands: List[List[str]]
    exitCode: Optional[int] = None
    durationSeconds: Optional[float] = None


class Run(BaseModel):
    runId: str
    repoUrl: str
    status: RunStatus
    createdAt: datetime
    startedAt: Optional[datetime] = None
    endedAt: Optional[datetime] = None
    detectedEcosystem: Optional[AllowedEcosystem] = None
    steps: List[RunStepResult] = Field(default_factory=list)
    notes: Dict[str, str] = Field(default_factory=dict)

    class Config:
        use_enum_values = True


class RunRequest(BaseModel):
    repoUrl: str


class ArtifactItem(BaseModel):
    path: str
    size: int
