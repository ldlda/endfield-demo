"""Shared lookups for per-user application directories."""

import os
from pathlib import Path


def user_base_directory(variable: str, home_subdirectory: str) -> Path:
    """Use an absolute override or anchor the fallback to the user's home."""
    configured = Path(os.environ.get(variable, ""))
    return configured if configured.is_absolute() else Path.home() / home_subdirectory


def windows_app_directory() -> Path:
    """Return the shared Windows root for config and logs without creating it."""
    return user_base_directory("LOCALAPPDATA", "AppData/Local") / "endfield-helper"
