"""Build consistent lookups for saved configuration and the running workspace.

Indexes keep the original record objects; they do not clone records or save
changes. Duplicate IDs and dangling references fail here for every caller.
"""

from __future__ import annotations

from collections.abc import Iterable
from dataclasses import dataclass
from typing import TYPE_CHECKING, Protocol

if TYPE_CHECKING:
    # Record annotations must not make the shared helper import the runtime model.
    from endfield_helper.profiles.model import Profile
    from endfield_helper.schedules.model import Schedule
    from endfield_helper.tasks.model import Task


class _Identified(Protocol):
    @property
    def id(self) -> str: ...


def _index_by_id[T: _Identified](records: Iterable[T], kind: str) -> dict[str, T]:
    """Index records without silently replacing an earlier duplicate."""
    indexed: dict[str, T] = {}
    for record in records:
        if record.id in indexed:
            raise ValueError(f"Duplicate {kind} ID: {record.id}")
        indexed[record.id] = record
    return indexed


@dataclass(frozen=True)
class WorkspaceIndex:
    """Validated lookups over the caller's existing records."""

    profiles: dict[str, Profile]
    tasks: dict[str, Task]
    schedules: dict[str, Schedule]


def index_workspace(
    profiles: Iterable[Profile],
    tasks: Iterable[Task],
    schedules: Iterable[Schedule] = (),
) -> WorkspaceIndex:
    """Build ID lookups and check task/profile and schedule/task references.

    Automation implementation lookup belongs to the runtime AppModel: saved
    configuration can be parsed without importing browser implementations.
    """
    index = WorkspaceIndex(
        profiles=_index_by_id(profiles, "profile"),
        tasks=_index_by_id(tasks, "task"),
        schedules=_index_by_id(schedules, "schedule"),
    )
    for task in index.tasks.values():
        if task.profile_id not in index.profiles:
            raise ValueError(f"Unknown profile for task {task.id}: {task.profile_id}")
    for schedule in index.schedules.values():
        for task_id in schedule.task_ids:
            if task_id not in index.tasks:
                raise ValueError(f"Unknown task for schedule {schedule.id}: {task_id}")
    return index
