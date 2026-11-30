"""Scheduler operations shared by the CLI and the workspace."""

import sys
from collections.abc import Sequence
from dataclasses import dataclass
from datetime import datetime
from pathlib import Path
from typing import Protocol

from endfield_helper.schedules.model import Schedule


@dataclass(frozen=True)
class LaunchAction:
    """An executable and its argument string as displayed by the backend."""

    path: str
    arguments: str
    working_directory: str


@dataclass(frozen=True)
class TaskStatus:
    """Runtime state and the backend's stored task definition."""

    path: str
    state: str
    enabled: bool
    last_run: datetime | None
    last_result: int
    next_run: datetime | None
    definition: str


@dataclass(frozen=True)
class RegistrationResult:
    """The path or error for one task submitted to the scheduler."""

    task_id: str
    path: str | None = None
    error: str | None = None


class SchedulerBackend(Protocol):
    @property
    def name(self) -> str: ...

    def build_action(self, config_path: Path, task_id: str) -> LaunchAction: ...

    def register_schedule(
        self,
        config_path: Path,
        schedule: Schedule,
        task_ids: Sequence[str] | None = None,
        *,
        validate_only: bool = False,
    ) -> list[RegistrationResult]: ...

    def update_schedule(
        self, config_path: Path, schedule: Schedule, task_id: str | None = None
    ) -> str: ...

    def query_schedule(
        self, config_path: Path, schedule: Schedule, task_id: str | None = None
    ) -> TaskStatus: ...


def scheduler_backend() -> SchedulerBackend | None:
    """Select a backend for the current OS, if implemented."""
    if sys.platform == "win32":
        from endfield_helper.schedules import windows

        return windows
    return None


def require_scheduler() -> SchedulerBackend:
    """Return the current backend or raise a user-facing availability error."""
    backend = scheduler_backend()
    if backend is None:
        raise ValueError("Task scheduling is currently supported on Windows only.")
    return backend
