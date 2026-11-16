"""Serializable task records and async automation actions shared by all callers."""

from abc import ABC, abstractmethod
from datetime import time
from enum import StrEnum
from pathlib import Path
from typing import Literal, Self

from pydantic import BaseModel, ConfigDict, Field, field_validator

from endfield_helper.indexing import index_workspace


class Profile(BaseModel):
    """A saved identity whose settings are interpreted by the automation.

    These are the browser settings Endfield needs today. The user-data root
    and the Chrome subprofile are distinct: changing either changes identity.
    """

    model_config = ConfigDict(extra="forbid")

    id: str = Field(min_length=1)
    name: str = Field(min_length=1)
    data_dir: Path
    directory: str = "Default"

    @classmethod
    def default(cls) -> Self:
        """Describe the existing project browser identity for the mock demo."""
        return cls(
            id="default",
            name="Default Profile",
            data_dir=Path("chrome-data-dir"),
            directory="Default",
        )


class Task(BaseModel):
    """One reusable automation configured to run with one saved identity."""

    model_config = ConfigDict(extra="forbid")

    id: str = Field(min_length=1)
    name: str = Field(min_length=1)
    automation_id: str = Field(min_length=1)
    profile_id: str = Field(min_length=1)


class Schedule(BaseModel):
    """Run one task daily at a local wall-clock time; no OS task is created."""

    model_config = ConfigDict(extra="forbid")

    id: str = Field(min_length=1)
    name: str = Field(min_length=1)
    task_id: str = Field(min_length=1)
    kind: Literal["daily"] = "daily"
    at: time

    @field_validator("at")
    @classmethod
    def local_time_only(cls, value: time) -> time:
        """Avoid promising timezone conversion the scheduler does not implement."""
        if value.tzinfo is not None:
            raise ValueError("Daily schedules use local time without a timezone offset")
        return value


class ClaimResult(StrEnum):
    """Domain outcomes; callers choose how to display or report them."""

    SUCCESS = "success"
    ALREADY_CLAIMED = "already_claimed"
    LOGIN_REQUIRED = "login_required"


class Automation(ABC):
    """Interpret profile settings without depending on screens or scheduling."""

    @abstractmethod
    async def claim(self, profile: Profile) -> ClaimResult:
        """Attempt a claim without opening interactive login."""

    @abstractmethod
    async def login(self, profile: Profile) -> None:
        """Complete login; errors and cancellation may propagate."""


class AppModel:
    """Resolve task/profile references and invoke injected implementations.

    This registry is in memory. IDs are ordinary config keys and do not require
    a database. A LOGIN_REQUIRED result never opens a browser by itself.
    """

    def __init__(
        self,
        profiles: list[Profile],
        tasks: list[Task],
        automations: dict[str, Automation],
    ) -> None:
        records = index_workspace(profiles, tasks)
        self.profiles = records.profiles
        self.tasks = records.tasks
        self.automations = dict(automations)
        for task in self.tasks.values():
            if task.automation_id not in self.automations:
                raise ValueError(
                    f"Unknown automation for task {task.id}: {task.automation_id}"
                )

    def _resolve(self, task_id: str) -> tuple[Automation, Profile]:
        """Look up behavior and identity using stable IDs, never display labels."""
        task = self.tasks[task_id]
        return self.automations[task.automation_id], self.profiles[task.profile_id]

    async def claim(self, task_id: str) -> ClaimResult:
        automation, profile = self._resolve(task_id)
        return await automation.claim(profile)

    async def login(self, task_id: str) -> None:
        automation, profile = self._resolve(task_id)
        await automation.login(profile)
