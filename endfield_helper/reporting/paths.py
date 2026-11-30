"""Platform-specific locations for persistent background logs."""

import sys
from pathlib import Path

from endfield_helper.app.paths import user_base_directory, windows_app_directory


def log_directory() -> Path:
    """Return an absolute per-user log directory without creating it."""
    if sys.platform == "win32":
        return windows_app_directory() / "logs"
    if sys.platform == "darwin":
        return Path.home() / "Library" / "Logs" / "endfield-helper"

    base = user_base_directory("XDG_STATE_HOME", ".local/state")
    return base / "endfield-helper" / "logs"
