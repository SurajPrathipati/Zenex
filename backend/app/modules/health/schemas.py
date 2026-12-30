from typing import Literal

from pydantic import BaseModel


class DependencyStatus(BaseModel):
    status: Literal["ok", "error"]
    latency_ms: float | None = None
    error: str | None = None


class HealthResponse(BaseModel):
    status: Literal["ok", "degraded"]
    service: str
    version: str
    environment: str
    timestamp: str
    checks: dict[str, DependencyStatus]


class LivenessResponse(BaseModel):
    status: Literal["alive"]
    service: str
    version: str


class PlatformMetaResponse(BaseModel):
    name: str
    tagline: str
    version: str
    environment: str
    api_prefix: str
    architecture: str
    active_phase: str
