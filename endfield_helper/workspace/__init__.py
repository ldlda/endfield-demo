"""Serializable task records and async automation actions shared by all callers."""

from abc import ABC, abstractmethod
from collections.abc import Iterator
from contextlib import contextmanager
from datetime import time
from enum import StrEnum
from pathlib import Path
from typing import Literal, Self

from pydantic import BaseModel, ConfigDict, Field, field_validator

from endfield_helper.workspace.indexing import index_workspace


class Profile(BaseModel):
    """A saved identity whose settings are interpreted by the automation.

    These are the browser settings Endfield needs today. The user-data root
    and the Chrome subprofile are distinct: changing either changes identity.
    """

    model_config = ConfigDict(extra="forbid")

    id: str = Field(min_length=1)
    name: str = Field(min_length=1)
    data_dir: Path
    directory: str = Field(default="Default", min_length=1)

    @field_validator("data_dir", mode="before")
    @classmethod
    def nonempty_data_dir(cls, value: object) -> object:
        """An empty string must not silently become the current directory."""
        if isinstance(value, str) and not value.strip():
            raise ValueError("Choose a browser data directory")
        return value

    @field_validator("directory")
    @classmethod
    def nonempty_directory(cls, value: str) -> str:
        if not value.strip():
            raise ValueError("Choose a Chrome profile directory")
        return value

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
    """Desired timing and execution policy for one task; no OS task is created.

    Catch-up means one run when available after missing one or more scheduled
    runs. Omitting retry means waiting for the next scheduled run after failure.
    Backends must implement these semantics rather than copying native defaults.
    """

    model_config = ConfigDict(extra="forbid")

    id: str = Field(min_length=1)
    name: str = Field(min_length=1)
    task_id: str = Field(min_length=1)
    timing: DailyAt
    catch_up: bool = Field(strict=True)
    retry: Retry | None = None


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
        # Keep the supplied config list coherent with edits made through actions.
        # This is in-memory state only; no action writes the configuration file.
        self._task_records = tasks
        self._profile_records = profiles
        self._active_profiles: dict[str, int] = {}
        self.automations = dict(automations)
        for task in self.tasks.values():
            if task.automation_id not in self.automations:
                raise ValueError(
                    f"Unknown automation for task {task.id}: {task.automation_id}"
                )

    def create_profile(self, profile: Profile) -> None:
        """Add an identity's settings without creating any browser files."""
        if profile.id in self.profiles:
            raise ValueError(f"Duplicate profile ID: {profile.id}")
        self._profile_records.append(profile)
        self.profiles[profile.id] = profile

    def update_profile(self, profile: Profile) -> None:
        """Keep task links stable and reject edits while this identity is in use."""
        if profile.id not in self.profiles:
            raise ValueError(f"Unknown profile: {profile.id}")
        if self._active_profiles.get(profile.id, 0):
            raise ValueError(
                "Profile is in use. Finish or cancel its action before editing."
            )
        position = next(
            index
            for index, record in enumerate(self._profile_records)
            if record.id == profile.id
        )
        self._profile_records[position] = profile
        self.profiles[profile.id] = profile

    @contextmanager
    def _using_profile(self, profile_id: str) -> Iterator[None]:
        """Prevent identity edits until every action using it finishes or cancels."""
        self._active_profiles[profile_id] = self._active_profiles.get(profile_id, 0) + 1
        try:
            yield
        finally:
            remaining = self._active_profiles[profile_id] - 1
            if remaining:
                self._active_profiles[profile_id] = remaining
            else:
                del self._active_profiles[profile_id]

    def _validate_task(self, task: Task) -> None:
        """Check a proposed edit before changing either records or lookups."""
        index_workspace(self.profiles.values(), [task])
        if task.automation_id not in self.automations:
            raise ValueError(
                f"Unknown automation for task {task.id}: {task.automation_id}"
            )

    def create_task(self, task: Task) -> None:
        """Add a task without silently replacing an existing ID."""
        if task.id in self.tasks:
            raise ValueError(f"Duplicate task ID: {task.id}")
        self._validate_task(task)
        self._task_records.append(task)
        self.tasks[task.id] = task

    def update_task(self, task: Task) -> None:
        """Replace a task's settings while preserving its scheduling identity."""
        if task.id not in self.tasks:
            raise ValueError(f"Unknown task: {task.id}")
        self._validate_task(task)
        position = next(
            index
            for index, record in enumerate(self._task_records)
            if record.id == task.id
        )
        self._task_records[position] = task
        self.tasks[task.id] = task

    def _resolve(self, task_id: str) -> tuple[Automation, Profile]:
        """Look up behavior and identity using stable IDs, never display labels."""
        task = self.tasks[task_id]
        return self.automations[task.automation_id], self.profiles[task.profile_id]

    async def claim(self, task_id: str) -> ClaimResult:
        automation, profile = self._resolve(task_id)
        with self._using_profile(profile.id):
            return await automation.claim(profile)

    async def login(self, task_id: str) -> None:
        automation, profile = self._resolve(task_id)
        with self._using_profile(profile.id):
            await automation.login(profile)
