from datetime import datetime
from typing import Literal

from pydantic import BaseModel


class MetaInfo(BaseModel):
    request_id: str


class HealthPayload(BaseModel):
    status: Literal["ok"]
    service: str
    version: str
    environment: str
    timestamp: datetime


class HealthResponse(BaseModel):
    data: HealthPayload
    meta: MetaInfo


class DependencyStatus(BaseModel):
    status: Literal["ok", "unavailable"]
    detail: str | None = None


class ReadinessPayload(BaseModel):
    status: Literal["ok", "degraded"]
    service: str
    version: str
    environment: str
    timestamp: datetime
    dependencies: dict[str, DependencyStatus]


class ReadinessResponse(BaseModel):
    data: ReadinessPayload
    meta: MetaInfo
