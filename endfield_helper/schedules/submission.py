"""Apply saved workspace schedules through a scheduler backend."""

from pathlib import Path
from typing import Literal

from endfield_helper.config import Config
from endfield_helper.schedules.backend import RegistrationResult, SchedulerBackend
from endfield_helper.schedules.model import Schedule

type ScheduleWrite = Literal["register", "update"]
type ScheduleSubmission = ScheduleWrite | Literal["validate"]


def submit_saved_schedule(
    scheduler: SchedulerBackend,
    path: Path,
    schedule: Schedule,
    task_ids: list[str],
    operation: ScheduleSubmission,
) -> list[RegistrationResult]:
    """Use the on-disk definition that the scheduled launcher will read."""
    saved = Config.load(path)
    saved_schedule = next(
        (item for item in saved.schedules if item.id == schedule.id), None
    )
    if saved_schedule is None or saved_schedule != schedule:
        raise ValueError("Save the schedule with Ctrl+S before continuing.")
    if operation != "update":
        return scheduler.register_schedule(
            path, saved_schedule, task_ids, validate_only=operation == "validate"
        )

    results = []
    for task_id in task_ids:
        try:
            entry = scheduler.update_schedule(path, saved_schedule, task_id)
        except (OSError, ValueError) as error:
            results.append(RegistrationResult(task_id, error=str(error)))
        else:
            results.append(RegistrationResult(task_id, path=entry))
    return results
