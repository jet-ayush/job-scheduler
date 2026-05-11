from datetime import datetime, timedelta, timezone
from typing import Any
from uuid import UUID

from pydantic import BaseModel, Field, field_validator


class JobCreate(BaseModel):
    kind: str = Field(min_length=1, max_length=100)
    payload: dict[str, Any] = Field(default_factory=dict)
    queue: str = Field(default="default", min_length=1, max_length=100)
    priority: int = Field(default=5, ge=0, le=9)
    run_at: datetime | None = None
    delay_seconds: int | None = Field(default=None, ge=0)
    max_attempts: int = Field(default=3, ge=1, le=25)

    @field_validator("run_at")
    @classmethod
    def ensure_timezone(cls, value: datetime | None) -> datetime | None:
        if value is not None and value.tzinfo is None:
            return value.replace(tzinfo=timezone.utc)
        return value

    def scheduled_time(self) -> datetime:
        if self.run_at is not None:
            return self.run_at
        if self.delay_seconds is not None:
            return datetime.now(timezone.utc) + timedelta(seconds=self.delay_seconds)
        return datetime.now(timezone.utc)


class JobResponse(BaseModel):
    id: UUID
    kind: str
    queue: str
    payload: dict[str, Any]
    priority: int
    status: str
    run_at: datetime
    max_attempts: int
    attempts: int
    locked_by: str | None
    locked_at: datetime | None
    last_error: str | None
    result: dict[str, Any] | None
    created_at: datetime
    updated_at: datetime


class AttemptResponse(BaseModel):
    id: int
    job_id: UUID
    worker_id: str
    attempt_number: int
    started_at: datetime
    finished_at: datetime | None
    success: bool | None
    error: str | None
