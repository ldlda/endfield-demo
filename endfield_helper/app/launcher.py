"""Windows GUI entry point for opening the workspace or running a task quietly."""

import subprocess
import sys
from pathlib import Path

from endfield_helper.app.executables import windows_launcher


def open_in_terminal(config_path: Path | None) -> int:
    """Reuse a terminal if attached, otherwise let Windows host a new console."""
    from endfield_helper.cli import open_workspace

    if (
        sys.stdin is not None
        and sys.stdout is not None
        and sys.stdin.isatty()
        and sys.stdout.isatty()
    ):
        return open_workspace(config_path)
    if sys.platform != "win32":
        raise ValueError("Open endfield-helper from a terminal on this platform.")

    # The sibling console launcher lets Windows pick the default terminal
    # host. A frozen executable cannot act as a python -m interpreter.
    command = [str(windows_launcher("console"))]
    if config_path is None:
        command.append("--in-memory")
    else:
        command.extend(("--config", str(config_path.resolve())))
    try:
        subprocess.Popen(command, creationflags=subprocess.CREATE_NEW_CONSOLE)
    except OSError as error:
        raise OSError(f"Could not open a terminal: {error}") from error
    return 0


def main() -> int:
    """Only the default workspace action needs a terminal."""
    from endfield_helper.cli import main as dispatch

    return dispatch(workspace_handler=open_in_terminal)
