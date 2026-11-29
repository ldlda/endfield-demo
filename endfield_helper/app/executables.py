"""Find Windows launchers in either a Python install or the frozen bundle."""

import sys
import sysconfig
from pathlib import Path
from typing import Literal


def windows_launcher(kind: Literal["console", "gui"]) -> Path:
    """Return the launcher from the current install, independent of PATH."""
    if sys.platform != "win32":
        raise ValueError("Windows launchers require Windows.")
    directory = (
        Path(sys.executable).parent
        if getattr(sys, "frozen", False)
        else Path(sysconfig.get_path("scripts"))
    )
    filename = "endfield-helper.exe" if kind == "console" else "endfield-helper-gui.exe"
    launcher = directory / filename
    if not launcher.is_file():
        raise ValueError(f"Windows launcher is missing: {launcher}")
    return launcher
