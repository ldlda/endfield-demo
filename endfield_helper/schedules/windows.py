"""Translate saved schedules into Windows Task Scheduler settings."""

import subprocess
import sys
import sysconfig
from dataclasses import dataclass
from datetime import date, datetime
from hashlib import sha256
from os.path import normcase
from pathlib import Path
from typing import Any

from endfield_helper.schedules.model import Schedule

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


@dataclass(frozen=True)
class WindowsExecAction:
    """The executable, Windows argument string, and working directory."""

    path: str
    arguments: str
    working_directory: str


@dataclass(frozen=True)
class WindowsTaskStatus:
    """Runtime state and effective definition read from Task Scheduler."""

    path: str
    state: str
    enabled: bool
    last_run: datetime | None
    last_result: int
    next_run: datetime | None
    xml: str


def _task_time(value: datetime | None) -> datetime | None:
    """COM uses a zero DATE, in 1899, when a task has no run time."""
    return value if value is not None and value.year > 1899 else None


def query_schedule(config_path: Path, schedule: Schedule) -> WindowsTaskStatus:
    """Read the registered task without generating or applying any settings."""
    if sys.platform != "win32":
        raise ValueError("Windows Task Scheduler requires Windows.")
    _single_task_id(schedule)
    from pythoncom import CoInitialize, CoUninitialize
    from pywintypes import com_error
    from win32com.client import Dispatch

    name = _task_name(config_path, schedule.id)
    path = f"{TASK_FOLDER}\\{name}"
    # Textual can query from a worker thread, which needs its own COM apartment.
    CoInitialize()
    service = task = None
    try:
        service = Dispatch("Schedule.Service")
        service.Connect()
        task = service.GetFolder(TASK_FOLDER).GetTask(name)
        return WindowsTaskStatus(
            path=task.Path,
            state=TASK_STATES.get(task.State, "Unknown"),
            enabled=bool(task.Enabled),
            last_run=_task_time(task.LastRunTime),
            last_result=task.LastTaskResult,
            next_run=_task_time(task.NextRunTime),
            xml=task.Xml,
        )
    except com_error as error:
        if _com_status(error) == COM_FILE_NOT_FOUND:
            message = f"Windows task is not registered: {path}"
        else:
            message = f"Windows Task Scheduler: {_com_error_message(error)}"
    finally:
        # Release COM proxies before tearing down the worker's apartment.
        task = service = None
        CoUninitialize()
    raise ValueError(message)


def build_action(config_path: Path, task_id: str) -> WindowsExecAction:
    """Use the current installation's console-free task entry point."""
    if sys.platform != "win32":
        raise ValueError("Windows Task Scheduler actions require Windows.")
    launcher = Path(sysconfig.get_path("scripts")) / "endfield-helper-gui.exe"
    if not launcher.is_file():
        raise ValueError(f"Windows task launcher is missing: {launcher}")

    config_path = config_path.resolve()
    # Task Scheduler takes the executable and its argument string separately.
    arguments = subprocess.list2cmdline(
        ["--config", str(config_path), "run", "--", task_id]
    )
    return WindowsExecAction(str(launcher), arguments, str(config_path.parent))


def _single_task_id(schedule: Schedule) -> str:
    """Keep existing registration identities until pair reconciliation is available."""
    if len(schedule.task_ids) != 1:
        raise ValueError(
            "Windows registration and status currently require one task per schedule. Use schedule preview to inspect multiple actions."
        )
    return schedule.task_ids[0]


def _task_name(config_path: Path, schedule_id: str) -> str:
    """Give each config path and schedule ID a stable Windows task name."""
    # The NUL separates the two inputs to the hash. Windows paths cannot contain
    # it, so the boundary is unambiguous. Only the hex digest goes to Windows.
    identity = f"{normcase(str(config_path.resolve()))}\0{schedule_id}"
    return f"Endfield Helper-{sha256(identity.encode()).hexdigest()[:24]}"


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
    service: Any, config_path: Path, schedule: Schedule, action: WindowsExecAction
) -> Any:
    """Build an in-memory COM definition for the saved schedule."""
    retry = schedule.retry
    # NewTask(0) allocates an unregistered definition. The reserved flags
    # argument must be zero. Discarding this object leaves no task behind.
    definition = service.NewTask(0)
    definition.RegistrationInfo.Description = (
        f"{schedule.name} ({schedule.id}) from {config_path.resolve()}"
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


def _submit_definition(service: Any, name: str, definition: Any, operation: int) -> str:
    """Choose the target folder and ask Windows to validate or write the task."""
    if operation == TASK_VALIDATE_ONLY:
        # Use the root so validation can run before our folder exists.
        folder = service.GetFolder("\\")
    elif operation == TASK_UPDATE:
        folder = service.GetFolder(TASK_FOLDER)
        # A schedule edit should not turn a paused task back on.
        definition.Settings.Enabled = folder.GetTask(name).Enabled
    else:
        folder = _registration_folder(service)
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
    config_path: Path, schedule: Schedule, *, validate_only: bool = False
) -> str:
    """Create a daily task for the current interactive user, or validate it."""
    operation = TASK_VALIDATE_ONLY if validate_only else TASK_CREATE
    return _submit_schedule(config_path, schedule, operation)


def update_schedule(config_path: Path, schedule: Schedule) -> str:
    """Replace an existing Windows task with the saved schedule definition."""
    return _submit_schedule(config_path, schedule, TASK_UPDATE)


def _submit_schedule(config_path: Path, schedule: Schedule, operation: int) -> str:
    action = build_action(config_path, _single_task_id(schedule))
    retry = schedule.retry
    if retry is not None and not 60 <= retry.delay_seconds <= 31 * 86400:
        raise ValueError(
            "Windows requires a retry interval between 1 minute and 31 days."
        )

    # Import Windows-only bindings after build_action has checked the platform.
    from pywintypes import com_error
    from win32com.client import Dispatch

    try:
        service = Dispatch("Schedule.Service")
        service.Connect()
        definition = _build_definition(service, config_path, schedule, action)
        return _submit_definition(
            service, _task_name(config_path, schedule.id), definition, operation
        )
    except com_error as error:
        raise ValueError(
            f"Windows Task Scheduler: {_com_error_message(error)}"
        ) from error
