"""In-memory workspace actions shared by the CLI and Textual."""

from collections.abc import Generator
from contextlib import contextmanager

from endfield_helper.app.indexing import index_workspace
from endfield_helper.automations.model import Automation, ClaimResult
from endfield_helper.profiles.model import Profile
from endfield_helper.tasks.model import Task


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
    def _using_profile(self, profile_id: str) -> Generator[None]:
        """Track active uses so profile edits wait for the last action to finish.

        The count belongs to this model's event loop. Actions can overlap and
        other processes have their own counts.
        """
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
        """Attempt a claim for the selected task and profile."""
        automation, profile = self._resolve(task_id)
        with self._using_profile(profile.id):
            return await automation.claim(profile)

    async def login(self, task_id: str) -> None:
        """Open interactive login for the selected task and profile."""
        automation, profile = self._resolve(task_id)
        with self._using_profile(profile.id):
            await automation.login(profile)
