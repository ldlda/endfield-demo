"""Saved schedules and timing policies."""

from datetime import time
from typing import Annotated, Literal

from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator


class DailyAt(BaseModel):
    """Run every day at a chosen time in the computer's local timezone."""

    model_config = ConfigDict(extra="forbid")

    kind: Literal["daily"] = "daily"
    at: time

    @field_validator("at")
    @classmethod
    def local_time_only(cls, value: time) -> time:
        """The scheduler adapter owns local clock changes, not UTC conversion."""
        if value.tzinfo is not None:
            raise ValueError("Daily schedules use local time without a timezone offset")
        return value


class Retry(BaseModel):
    """After failure, wait this delay and make up to count additional attempts."""

    model_config = ConfigDict(extra="forbid")

    count: int = Field(strict=True, gt=0)
    delay_seconds: int = Field(strict=True, gt=0)


class Schedule(BaseModel):
    """Desired timing and execution policy shared by selected tasks.

    Catch-up means one run when available after missing one or more scheduled
    runs. Omitting retry means waiting for the next scheduled run after failure.
    Backends must implement these semantics rather than copying native defaults.
    """

    model_config = ConfigDict(extra="forbid")

    id: str = Field(min_length=1)
    name: str = Field(min_length=1)
    task_ids: list[Annotated[str, Field(min_length=1)]] = Field(default_factory=list)
    timing: DailyAt
    catch_up: bool = Field(strict=True)
    retry: Retry | None = None

    @model_validator(mode="before")
    @classmethod
    def migrate_task_id(cls, value: object) -> object:
        """Normalize the legacy single-task spelling at the config boundary."""
        if not isinstance(value, dict) or "task_id" not in value:
            return value
        if "task_ids" in value:
            raise ValueError("Specify task_ids or legacy task_id, not both")
        migrated = dict(value)
        migrated["task_ids"] = [migrated.pop("task_id")]
        return migrated

    @field_validator("task_ids")
    @classmethod
    def unique_task_ids(cls, values: list[str]) -> list[str]:
        if len(values) != len(set(values)):
            raise ValueError("Select each task only once")
        return values
