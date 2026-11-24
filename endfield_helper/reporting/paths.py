"""Platform-specific locations for persistent background logs."""

import os
import sys
from pathlib import Path


def log_directory() -> Path:
    """Return an absolute per-user log directory without creating it."""
    if sys.platform == "win32":
        configured = Path(os.environ.get("LOCALAPPDATA", ""))
        base = configured if configured.is_absolute() else Path.home() / "AppData/Local"
        return base / "endfield-helper" / "logs"
    if sys.platform == "darwin":
        return Path.home() / "Library" / "Logs" / "endfield-helper"

    # XDG ignores relative paths and defaults to ~/.local/state when unset.
    configured = Path(os.environ.get("XDG_STATE_HOME", ""))
    base = configured if configured.is_absolute() else Path.home() / ".local/state"
    return base / "endfield-helper" / "logs"
