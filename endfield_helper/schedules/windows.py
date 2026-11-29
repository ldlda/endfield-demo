"""Translate saved schedules into Windows Task Scheduler settings."""

import subprocess
import sys
import sysconfig
from dataclasses import dataclass
from pathlib import Path

from endfield_helper.schedules.model import Schedule


@dataclass(frozen=True)
class WindowsExecAction:
    """The executable, Windows argument string, and working directory."""

    path: str
    arguments: str
    working_directory: str


def build_action(config_path: Path, schedule: Schedule) -> WindowsExecAction:
    """Use the current installation's console-free task entry point."""
    if sys.platform != "win32":
        raise ValueError("Windows Task Scheduler actions require Windows.")
    launcher = Path(sysconfig.get_path("scripts")) / "endfield-helper-gui.exe"
    if not launcher.is_file():
        raise ValueError(f"Windows task launcher is missing: {launcher}")

    config_path = config_path.resolve()
    # Task Scheduler takes the executable and its argument string separately.
    arguments = subprocess.list2cmdline(
        ["--config", str(config_path), "run", "--", schedule.task_id]
    )
    return WindowsExecAction(str(launcher), arguments, str(config_path.parent))
