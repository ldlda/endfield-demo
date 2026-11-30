"""Translate saved schedules into Windows Task Scheduler settings."""

import subprocess
import sys
from collections.abc import Sequence
from datetime import date, datetime
from hashlib import sha256
from os.path import normcase
from pathlib import Path
from typing import Any
from xml.etree import ElementTree

from endfield_helper.app.executables import windows_launcher
from endfield_helper.schedules.backend import (
    LaunchAction,
    RegistrationResult,
    TaskStatus,
)
from endfield_helper.schedules.model import Schedule

name = "Windows"

# Values from the Task Scheduler COM enums. Different enums can reuse a value.
TASK_VALIDATE_ONLY = 1
TASK_CREATE = 2
TASK_UPDATE = 4
TASK_LOGON_INTERACTIVE_TOKEN = 3
TASK_TRIGGER_DAILY = 2
TASK_ACTION_EXEC = 0
TASK_INSTANCES_PARALLEL = 0
TASK_FOLDER = r"\Endfield Helper"
COM_FILE_NOT_FOUND = 0x80070002
COM_ALREADY_EXISTS = 0x800700B7
TASK_STATES = {0: "Unknown", 1: "Disabled", 2: "Queued", 3: "Ready", 4: "Running"}


def _task_time(value: datetime | None) -> datetime | None:
    """COM uses a zero DATE, in 1899, when a task has no run time."""
    return value if value is not None and value.year > 1899 else None


def query_schedule(
    config_path: Path, schedule: Schedule, task_id: str | None = None
) -> TaskStatus:
    """Read the registered task without generating or applying any settings."""
    if sys.platform != "win32":
        raise ValueError("Windows Task Scheduler requires Windows.")
    task_id = _resolve_task_id(schedule, task_id)
    from pythoncom import CoInitialize, CoUninitialize
    from pywintypes import com_error
    from win32com.client import Dispatch

    name = _task_name(config_path, schedule.id, task_id)
    path = f"{TASK_FOLDER}\\{name}"
    # Textual can query from a worker thread, which needs its own COM apartment.
    CoInitialize()
    service = folder = task = None
    try:
        service = Dispatch("Schedule.Service")
        service.Connect()
        folder = service.GetFolder(TASK_FOLDER)
        legacy = _legacy_task_name(folder, config_path, schedule.id, task_id)
        task = folder.GetTask(legacy or name)
        return TaskStatus(
            path=task.Path,
            state=TASK_STATES.get(task.State, "Unknown"),
            enabled=bool(task.Enabled),
            last_run=_task_time(task.LastRunTime),
            last_result=task.LastTaskResult,
            next_run=_task_time(task.NextRunTime),
            definition=task.Xml,
        )
    except com_error as error:
        if _com_status(error) == COM_FILE_NOT_FOUND:
            message = f"Windows task is not registered: {path}"
        else:
            message = f"Windows Task Scheduler: {_com_error_message(error)}"
    finally:
        # Release COM proxies before tearing down the worker's apartment.
        task = folder = service = None
        CoUninitialize()
    raise ValueError(message)


def build_action(config_path: Path, task_id: str) -> LaunchAction:
    """Use the current installation's console-free task entry point."""
    launcher = windows_launcher("gui")
    config_path = config_path.resolve()
    return LaunchAction(
        str(launcher), _action_arguments(config_path, task_id), str(config_path.parent)
    )


def _action_arguments(config_path: Path, task_id: str) -> str:
    # Task Scheduler takes the executable and its argument string separately.
    return subprocess.list2cmdline(
        ["--config", str(config_path.resolve()), "run", "--", task_id]
    )


def _resolve_task_id(schedule: Schedule, task_id: str | None) -> str:
    """Allow the task ID to be omitted when the pair is unambiguous."""
    if task_id is None:
        if len(schedule.task_ids) != 1:
            raise ValueError("Specify one linked task ID for this schedule.")
        return schedule.task_ids[0]
    if task_id not in schedule.task_ids:
        raise ValueError(f"Task {task_id} is not linked to {schedule.id}.")
    return task_id


def _task_name(config_path: Path, schedule_id: str, task_id: str | None = None) -> str:
    """Name a pair, or reconstruct the old schedule-only name."""
    base = normcase(str(config_path.resolve()))
    identity = f"{base}\0{schedule_id}"
    if task_id is not None:
        # Prefix the pair format and length-frame IDs so arbitrary IDs stay distinct.
        identity = f"\0{base}\0{len(schedule_id)}:{schedule_id}{task_id}"
    return f"Endfield Helper-{sha256(identity.encode()).hexdigest()[:24]}"


def _legacy_task_name(
    folder: Any, config_path: Path, schedule_id: str, task_id: str
) -> str | None:
    """Keep a previously registered entry when its launch action matches the pair."""
    from pywintypes import com_error

    name = _task_name(config_path, schedule_id)
    try:
        task = folder.GetTask(name)
    except com_error as error:
        if _com_status(error) == COM_FILE_NOT_FOUND:
            return None
        raise
    root = ElementTree.fromstring(task.Xml)
    action = root.findtext("{*}Actions/{*}Exec/{*}Arguments")
    return name if action == _action_arguments(config_path, task_id) else None


def _com_error_message(error: Exception) -> str:
    """Use COM's optional description when pywin32 supplies it."""
    # EXCEPINFO is a tuple. Its third field is the human-readable description.
    info = getattr(error, "excepinfo", None)
    if isinstance(info, tuple) and len(info) > 2:
        description = info[2]
        if isinstance(description, str) and description:
            return description
    return str(error)


def _com_status(error: Exception) -> int | None:
    """Read the service's HRESULT, which COM may wrap in EXCEPINFO."""
    info = getattr(error, "excepinfo", None)
    code = info[5] if isinstance(info, tuple) and len(info) > 5 else None
    if not code:
        code = getattr(error, "hresult", None)
    return code & 0xFFFFFFFF if isinstance(code, int) else None


def _registration_folder(service: Any) -> Any:
    """Reuse the app folder or create it at first registration."""
    from pywintypes import com_error

    try:
        return service.GetFolder(TASK_FOLDER)
    except com_error as error:
        if _com_status(error) != COM_FILE_NOT_FOUND:
            raise
    try:
        return service.GetFolder("\\").CreateFolder(TASK_FOLDER[1:], None)
    except com_error as error:
        # Another registration may have created it since our lookup.
        if _com_status(error) != COM_ALREADY_EXISTS:
            raise
        return service.GetFolder(TASK_FOLDER)


def _build_definition(
    service: Any,
    config_path: Path,
    schedule: Schedule,
    task_id: str,
    action: LaunchAction,
) -> Any:
    """Build an in-memory COM definition for the saved schedule."""
    retry = schedule.retry
    # NewTask(0) allocates an unregistered definition. The reserved flags
    # argument must be zero. Discarding this object leaves no task behind.
    definition = service.NewTask(0)
    definition.RegistrationInfo.Description = (
        f"{schedule.name} ({schedule.id}) · {task_id} from {config_path.resolve()}"
    )
    definition.Principal.LogonType = TASK_LOGON_INTERACTIVE_TOKEN
    settings = definition.Settings
    settings.StartWhenAvailable = schedule.catch_up
    settings.MultipleInstances = TASK_INSTANCES_PARALLEL
    settings.ExecutionTimeLimit = "PT12H"
    # A battery transition should neither block a new run nor stop an active one.
    settings.DisallowStartIfOnBatteries = False
    settings.StopIfGoingOnBatteries = False
    if retry is not None:
        settings.RestartInterval = f"PT{retry.delay_seconds}S"
        settings.RestartCount = retry.count

    trigger = definition.Triggers.Create(TASK_TRIGGER_DAILY)
    trigger.DaysInterval = 1
    # An offset-free boundary keeps the trigger at local wall-clock time.
    trigger.StartBoundary = datetime.combine(
        date.today(), schedule.timing.at
    ).isoformat(timespec="seconds")
    exec_action = definition.Actions.Create(TASK_ACTION_EXEC)
    exec_action.Path = action.path
    exec_action.Arguments = action.arguments
    exec_action.WorkingDirectory = action.working_directory
    return definition


def _submit_definition(folder: Any, name: str, definition: Any, operation: int) -> str:
    """Ask Windows to validate or write the task."""
    if operation == TASK_UPDATE:
        # A schedule edit should not turn a paused task back on.
        definition.Settings.Enabled = folder.GetTask(name).Enabled
    folder.RegisterTaskDefinition(
        name,  # path: task name relative to this folder
        definition,  # definition: the task built in memory
        operation,  # flags: validate, create, or update
        None,  # userId: use the current user for this interactive task
        None,  # password: interactive logon uses the user's existing token
        TASK_LOGON_INTERACTIVE_TOKEN,  # logonType: run in that user's session
    )
    return f"{TASK_FOLDER}\\{name}"


def register_schedule(
    config_path: Path,
    schedule: Schedule,
    task_ids: Sequence[str] | None = None,
    *,
    validate_only: bool = False,
) -> list[RegistrationResult]:
    """Register each selected pair and report independent failures."""
    selected = list(dict.fromkeys(schedule.task_ids if task_ids is None else task_ids))
    if not selected:
        raise ValueError("Select at least one linked task to register.")
    unlinked = set(selected).difference(schedule.task_ids)
    if unlinked:
        raise ValueError(
            f"Tasks not linked to {schedule.id}: {', '.join(sorted(unlinked))}"
        )
    operation = TASK_VALIDATE_ONLY if validate_only else TASK_CREATE
    results = []
    for task_id in selected:
        try:
            path = _submit_schedule(config_path, schedule, task_id, operation)
        except (OSError, ValueError) as error:
            results.append(RegistrationResult(task_id, error=str(error)))
        else:
            results.append(RegistrationResult(task_id, path=path))
    return results


def update_schedule(
    config_path: Path, schedule: Schedule, task_id: str | None = None
) -> str:
    """Replace an existing Windows task with the saved schedule definition."""
    return _submit_schedule(
        config_path, schedule, _resolve_task_id(schedule, task_id), TASK_UPDATE
    )


def _submit_schedule(
    config_path: Path, schedule: Schedule, task_id: str, operation: int
) -> str:
    action = build_action(config_path, task_id)
    retry = schedule.retry
    if retry is not None and not 60 <= retry.delay_seconds <= 31 * 86400:
        raise ValueError(
            "Windows requires a retry interval between 1 minute and 31 days."
        )

    # Import Windows-only bindings after build_action has checked the platform.
    from pythoncom import CoInitialize, CoUninitialize
    from pywintypes import com_error
    from win32com.client import Dispatch

    CoInitialize()
    service = folder = definition = None
    try:
        service = Dispatch("Schedule.Service")
        service.Connect()
        definition = _build_definition(service, config_path, schedule, task_id, action)
        name = _task_name(config_path, schedule.id, task_id)
        if operation == TASK_VALIDATE_ONLY:
            # Use the root so validation can run before our folder exists.
            folder = service.GetFolder("\\")
        else:
            folder = (
                _registration_folder(service)
                if operation == TASK_CREATE
                else service.GetFolder(TASK_FOLDER)
            )
            name = _legacy_task_name(folder, config_path, schedule.id, task_id) or name
        return _submit_definition(folder, name, definition, operation)
    except com_error as error:
        raise ValueError(
            f"Windows Task Scheduler: {_com_error_message(error)}"
        ) from error
    finally:
        definition = folder = service = None
        CoUninitialize()
