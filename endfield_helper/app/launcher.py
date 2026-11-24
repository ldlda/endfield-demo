"""Windows GUI entry point for opening the workspace or running a task quietly."""

import argparse
import subprocess
import sys
from pathlib import Path


def open_in_terminal(args: argparse.Namespace, parser: argparse.ArgumentParser) -> int:
    """Reuse a terminal if attached, otherwise let Windows host a new console."""
    from endfield_helper.cli import open_workspace

    if (
        sys.stdin is not None
        and sys.stdout is not None
        and sys.stdin.isatty()
        and sys.stdout.isatty()
    ):
        return open_workspace(args, parser)
    if sys.platform != "win32":
        parser.error("Open endfield-helper from a terminal on this platform.")

    # A gui-script uses pythonw.exe. The console interpreter lets Windows pick
    # the user's default terminal host without requiring wt.exe or a shell.
    python = Path(sys.executable).with_name("python.exe")
    command = [str(python), "-m", "endfield_helper.cli"]
    if args.config is not None:
        command.extend(("--config", str(args.config.resolve())))
    try:
        subprocess.Popen(command, creationflags=subprocess.CREATE_NEW_CONSOLE)
    except OSError as error:
        parser.error(f"Could not open a terminal: {error}")
    return 0


def main() -> int:
    """Only the default workspace action needs a terminal."""
    from endfield_helper.cli import main as dispatch

    return dispatch(workspace_handler=open_in_terminal)
